
"""
Загрузка телеметрии UNITEK и событий АРМИТС.

Особенности:
- рекурсивный поиск месячных Parquet и CSV;
- чтение только необходимых столбцов;
- фильтрация по тегам из config.py;
- сохранение device_id и исходных dt;
- сохранение исходных дат АРМИТС без преобразования часового пояса;
- обработка ошибок отдельных файлов без остановки всей загрузки.
"""

from pathlib import Path

import pandas as pd

from config import (
    BASE_DIR,
    MANUFACTURER,
    OPERATOR_MANUFACTURER,
    TARGET_TAGS,
    TELEMETRY_COLUMNS,
    OPERATOR_REQUIRED_COLUMNS,
    OPERATOR_FILE_NAME,
)
from utils import setup_logger, ensure_dir


TELEMETRY_REQUIRED_COLUMNS = {
    "device_id",
    "alias",
    "value",
    "dt",
}

OPERATOR_REQUIRED_COLUMNS_SET = set(OPERATOR_REQUIRED_COLUMNS)

EMPTY_TELEMETRY_COLUMNS = [
    "device_id",
    "alias",
    "value",
    "dt",
]


def _empty_telemetry() -> pd.DataFrame:
    """Пустая таблица с ожидаемой структурой."""
    return pd.DataFrame(columns=EMPTY_TELEMETRY_COLUMNS)


def _read_telemetry_file(file_path: Path) -> pd.DataFrame:
    """
    Читает один файл телеметрии.

    Для Parquet и CSV загружает только необходимые столбцы.
    """

    suffix = file_path.suffix.lower()

    if suffix == ".parquet":
        df = pd.read_parquet(
            file_path,
            columns=EMPTY_TELEMETRY_COLUMNS,
        )

    elif suffix == ".csv":
        df = pd.read_csv(
            file_path,
            usecols=lambda column: column in TELEMETRY_REQUIRED_COLUMNS,
            low_memory=False,
        )

    else:
        raise ValueError(
            f"Неподдерживаемый формат файла: {suffix}"
        )

    missing = TELEMETRY_REQUIRED_COLUMNS - set(df.columns)

    if missing:
        raise ValueError(
            f"Отсутствуют обязательные колонки: {sorted(missing)}"
        )

    return df[EMPTY_TELEMETRY_COLUMNS]


def load_telemetry(
    well_id: str,
    base_dir: Path = None,
) -> pd.DataFrame:
    """
    Загружает телеметрию одной скважины.

    Ищет все Parquet и CSV внутри:
    BASE_DIR / UNITEK / well_id

    Возвращает исходные измерения без агрегации по времени.
    """

    base = Path(base_dir) if base_dir else Path(BASE_DIR)

    telemetry_dir = (
        base / MANUFACTURER / str(well_id)
    )

    logger = setup_logger(str(well_id), "data_loader")

    if not telemetry_dir.exists():
        logger.warning(
            f"Директория телеметрии не найдена: {telemetry_dir}"
        )
        return _empty_telemetry()

    all_files = sorted(
        list(telemetry_dir.rglob("*.parquet"))
        + list(telemetry_dir.rglob("*.csv"))
    )

    if not all_files:
        logger.warning(
            f"Файлы телеметрии не найдены: {telemetry_dir}"
        )
        return _empty_telemetry()

    logger.info(
        f"Скважина {well_id}: найдено файлов: {len(all_files)}"
    )

    target_tags = set(TARGET_TAGS)
    dataframes = []

    total_rows_read = 0
    total_rows_selected = 0
    failed_files = []

    for file_path in all_files:
        try:
            df = _read_telemetry_file(file_path)

            rows_read = len(df)
            total_rows_read += rows_read

            # Сохраняем только теги, включённые в конфигурацию.
            if target_tags:
                df = df[df["alias"].isin(target_tags)].copy()

            rows_selected = len(df)
            total_rows_selected += rows_selected

            if df.empty:
                logger.info(
                    f"{file_path.name}: "
                    f"нет строк с целевыми тегами"
                )
                continue

            dataframes.append(df)

            logger.info(
                f"{file_path.name}: "
                f"прочитано {rows_read:,}, "
                f"отобрано {rows_selected:,} строк"
            )

        except Exception as error:
            failed_files.append(file_path.name)

            logger.exception(
                f"Ошибка чтения {file_path.name}: {error}"
            )

    if not dataframes:
        logger.warning(
            "Не удалось получить строки телеметрии "
            "с целевыми тегами."
        )

        if failed_files:
            logger.warning(
                f"Файлов с ошибками: {len(failed_files)}"
            )

        return _empty_telemetry()

    result = pd.concat(
        dataframes,
        ignore_index=True,
        sort=False,
    )

    # Сортировка сохраняет исходные временные значения.
    # Преобразование часового пояса здесь не выполняется.
    result = result.sort_values(
        ["dt", "alias"],
        kind="stable",
        ignore_index=True,
    )

    logger.info(
        f"Загрузка скважины {well_id} завершена."
    )
    logger.info(
        f"Всего прочитано строк: {total_rows_read:,}"
    )
    logger.info(
        f"Строк с целевыми тегами: {total_rows_selected:,}"
    )
    logger.info(
        f"Итоговый размер таблицы: {len(result):,}"
    )
    logger.info(
        f"Ошибок чтения файлов: {len(failed_files)}"
    )

    return result


def load_operator_data(
    well_id: str,
    base_dir: Path = None,
) -> pd.DataFrame:
    """
    Загружает события АРМИТС из Простои.csv.

    Сохраняет все исходные столбцы.
    Даты оставляет строками: часовой пояс пока не подтверждён.
    """

    base = Path(base_dir) if base_dir else Path(BASE_DIR)

    operator_dir = (
        base / OPERATOR_MANUFACTURER / str(well_id)
    )

    operator_file = operator_dir / OPERATOR_FILE_NAME

    logger = setup_logger(str(well_id), "data_loader")

    if not operator_file.exists():
        logger.warning(
            f"Файл АРМИТС не найден: {operator_file}"
        )
        return pd.DataFrame()

    encodings = [
        "utf-8-sig",
        "cp1251",
        "utf-8",
    ]

    last_error = None

    for encoding in encodings:
        try:
            df = pd.read_csv(
                operator_file,
                sep=";",
                encoding=encoding,
                dtype={
                    "Дата_остановки": str,
                    "Дата_пуска": str,
                    "skw_id": str,
                },
                low_memory=False,
            )

            missing = (
                OPERATOR_REQUIRED_COLUMNS_SET
                - set(df.columns)
            )

            if missing:
                raise ValueError(
                    "В файле АРМИТС отсутствуют колонки: "
                    f"{sorted(missing)}"
                )

            logger.info(
                f"АРМИТС: загружено {len(df)} строк. "
                f"Кодировка: {encoding}"
            )

            return df

        except Exception as error:
            last_error = error

            logger.debug(
                f"Ошибка чтения с кодировкой {encoding}: "
                f"{error}"
            )

    logger.error(
        f"Не удалось загрузить {operator_file}. "
        f"Последняя ошибка: {last_error}"
    )

    return pd.DataFrame()


def save_results(
    df: pd.DataFrame,
    well_id: str,
    output_dir: Path,
    filename: str,
) -> Path:
    """Сохраняет результат в CSV."""

    ensure_dir(output_dir)

    output_path = (
        Path(output_dir)
        / f"{well_id}_{filename}.csv"
    )

    df.to_csv(
        output_path,
        index=False,
        encoding="utf-8-sig",
    )

    return output_path
