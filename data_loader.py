
"""
Загрузка и объединение CSV/Parquet файлов телеметрии и операторских данных.
"""

import logging
from pathlib import Path

import pandas as pd

from config import BASE_DIR, MANUFACTURER, OPERATOR_MANUFACTURER
from utils import setup_logger, ensure_dir


TELEMETRY_REQUIRED_COLUMNS = {"alias", "value", "dt"}

OPERATOR_REQUIRED_COLUMNS = {
    "skw_id",
    "НГДУ",
    "Цех",
    "Скважина",
    "Дата_остановки",
    "Дата_пуска",
    "Группа_простоя",
    "Подгруппа_простоя",
    "Причина_простоя",
}


def _empty_telemetry() -> pd.DataFrame:
    """Возвращает пустую таблицу телеметрии с ожидаемыми колонками."""
    return pd.DataFrame(
        columns=["device_id", "alias", "value", "dt"]
    )


def _read_telemetry_file(file_path: Path) -> pd.DataFrame:
    """Читает один файл телеметрии и проверяет его структуру."""

    if file_path.suffix.lower() == ".parquet":
        df = pd.read_parquet(file_path)

    elif file_path.suffix.lower() == ".csv":
        df = pd.read_csv(file_path)

    else:
        raise ValueError(f"Неподдерживаемый формат: {file_path.suffix}")

    missing = TELEMETRY_REQUIRED_COLUMNS - set(df.columns)

    if missing:
        raise ValueError(
            f"Отсутствуют обязательные колонки: {sorted(missing)}"
        )

    return df



def load_telemetry(well_id: str, base_dir: Path = None) -> pd.DataFrame:
    """Загружает все месячные CSV/Parquet-файлы телеметрии."""

    base = Path(base_dir) if base_dir else Path(BASE_DIR)
    telemetry_dir = base / MANUFACTURER / str(well_id)

    logger = setup_logger(str(well_id), "data_loader")

    if not telemetry_dir.exists():
        logger.warning(f"Директория не найдена: {telemetry_dir}")
        return pd.DataFrame(
            columns=["device_id", "alias", "value", "dt"]
        )

    all_files = sorted(
        list(telemetry_dir.rglob("*.parquet"))
        + list(telemetry_dir.rglob("*.csv"))
    )

    if not all_files:
        logger.warning(f"Файлы не найдены: {telemetry_dir}")
        return pd.DataFrame(
            columns=["device_id", "alias", "value", "dt"]
        )

    logger.info(f"Найдено файлов телеметрии: {len(all_files)}")

    dfs = []

    for file_path in all_files:
        try:
            if file_path.suffix.lower() == ".parquet":
                df = pd.read_parquet(file_path)
            else:
                df = pd.read_csv(file_path)

            required = {"device_id", "alias", "value", "dt"}
            missing = required - set(df.columns)

            if missing:
                logger.warning(
                    f"Пропущен {file_path.name}: отсутствуют {missing}"
                )
                continue

            dfs.append(df)
            logger.info(
                f"Загружен {file_path.name}: {len(df):,} строк"
            )

        except Exception as error:
            logger.error(
                f"Ошибка загрузки {file_path.name}: {error}"
            )

    if not dfs:
        return pd.DataFrame(
            columns=["device_id", "alias", "value", "dt"]
        )

    result = pd.concat(dfs, ignore_index=True, sort=False)

    logger.info(f"Всего загружено строк: {len(result):,}")

    return result


def load_operator_data(
    well_id: str,
    base_dir: Path = None
) -> pd.DataFrame:
    """
    Загружает операторские события из файла Простои.csv.

    Поддерживает UTF-8 и Windows-1251.
    Использует разделитель ';'.
    Не преобразует даты и не меняет исходные значения.
    """

    base = Path(base_dir) if base_dir else Path(BASE_DIR)

    operator_dir = base / OPERATOR_MANUFACTURER / str(well_id)
    operator_file = operator_dir / "Простои.csv"

    logger = setup_logger(str(well_id), "data_loader")

    if not operator_file.exists():
        logger.warning(
            f"Файл оператора не найден: {operator_file}"
        )
        return pd.DataFrame()

    encodings = ["utf-8-sig", "cp1251", "utf-8"]

    for encoding in encodings:
        try:
            df = pd.read_csv(
                operator_file,
                sep=";",
                encoding=encoding,
                dtype={"Дата_остановки": str, "Дата_пуска": str}
            )

            missing = OPERATOR_REQUIRED_COLUMNS - set(df.columns)

            if missing:
                raise ValueError(
                    f"Отсутствуют колонки: {sorted(missing)}"
                )

            logger.info(
                f"Загружен файл АРМИТС: {len(df)} строк, "
                f"кодировка: {encoding}"
            )

            return df

        except Exception as error:
            logger.debug(
                f"Не удалось прочитать файл с кодировкой "
                f"{encoding}: {error}"
            )

    logger.error(
        f"Не удалось загрузить файл АРМИТС: {operator_file}"
    )

    return pd.DataFrame()


def save_results(
    df: pd.DataFrame,
    well_id: str,
    output_dir: Path,
    filename: str
) -> Path:
    """Сохраняет DataFrame в CSV-файл."""

    ensure_dir(output_dir)

    output_path = (
        Path(output_dir) / f"{well_id}_{filename}.csv"
    )

    df.to_csv(
        output_path,
        index=False,
        encoding="utf-8-sig"
    )

    return output_path
