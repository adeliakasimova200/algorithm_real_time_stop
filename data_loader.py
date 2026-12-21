"""
Загрузка телеметрии UNITEK и событий АРМИТС.
"""
from pathlib import Path
import pandas as pd

from config import (
    BASE_DIR, MANUFACTURER, OPERATOR_MANUFACTURER, TARGET_TAGS,
    TELEMETRY_COLUMNS, OPERATOR_REQUIRED_COLUMNS, OPERATOR_FILE_NAME,
)
from utils import setup_logger, ensure_dir

TELEMETRY_REQUIRED_COLUMNS = {"device_id", "alias", "value", "dt"}
OPERATOR_REQUIRED_COLUMNS_SET = set(OPERATOR_REQUIRED_COLUMNS)
EMPTY_TELEMETRY_COLUMNS = ["device_id", "alias", "value", "dt"]


def _empty_telemetry() -> pd.DataFrame:
    return pd.DataFrame(columns=EMPTY_TELEMETRY_COLUMNS)


def _read_telemetry_file(file_path: Path) -> pd.DataFrame:
    suffix = file_path.suffix.lower()
    if suffix == ".parquet":
        df = pd.read_parquet(file_path, columns=EMPTY_TELEMETRY_COLUMNS)
    elif suffix == ".csv":
        df = pd.read_csv(
            file_path,
            usecols=lambda column: column in TELEMETRY_REQUIRED_COLUMNS,
            low_memory=False,
        )
    else:
        raise ValueError(f"Неподдерживаемый формат файла: {suffix}")

    missing = TELEMETRY_REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Отсутствуют обязательные колонки: {sorted(missing)}")
    return df[EMPTY_TELEMETRY_COLUMNS]


def _telemetry_files(telemetry_dir: Path, well_id: str) -> list[Path]:
    """Выбирает один набор исходных месячных файлов, не смешивая его с агрегатами."""
    parquet = sorted(telemetry_dir.rglob("*.parquet"))
    csv = sorted(telemetry_dir.rglob("*.csv"))

    # Если есть месячные Parquet, они приоритетны перед их CSV-копиями.
    monthly_parquet = [
        p for p in parquet
        if p.stem.startswith(f"{well_id}_") and len(p.stem) >= len(well_id) + 8
    ]
    if monthly_parquet:
        return monthly_parquet

    monthly_csv = [
        p for p in csv
        if p.stem.startswith(f"{well_id}_") and len(p.stem) >= len(well_id) + 8
        and not p.stem.lower().startswith("matched_stops")
    ]
    if monthly_csv:
        return monthly_csv

    # Резервный вариант для скважин с единым исходным файлом (например united_617.csv).
    candidates = parquet + csv
    valid = []
    for path in candidates:
        try:
            if path.suffix.lower() == ".csv":
                header = set(pd.read_csv(path, nrows=0).columns)
                if not TELEMETRY_REQUIRED_COLUMNS.issubset(header):
                    continue
            valid.append(path)
        except Exception:
            continue
    # Не загружаем одновременно единый агрегат и исходные месячные файлы.
    return valid


def load_telemetry(well_id: str, base_dir: Path = None) -> pd.DataFrame:
    base = Path(base_dir) if base_dir else Path(BASE_DIR)
    telemetry_dir = base / MANUFACTURER / str(well_id)
    logger = setup_logger(str(well_id), "data_loader")

    if not telemetry_dir.exists():
        logger.warning("Директория телеметрии не найдена: %s", telemetry_dir)
        return _empty_telemetry()

    all_files = _telemetry_files(telemetry_dir, str(well_id))
    if not all_files:
        logger.warning("Файлы телеметрии не найдены: %s", telemetry_dir)
        return _empty_telemetry()

    logger.info("Скважина %s: выбрано исходных файлов: %d", well_id, len(all_files))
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
            if target_tags:
                df = df[df["alias"].isin(target_tags)].copy()
            rows_selected = len(df)
            total_rows_selected += rows_selected
            if df.empty:
                logger.info("%s: нет строк с целевыми тегами", file_path.name)
                continue
            dataframes.append(df)
            logger.info("%s: прочитано %s, отобрано %s строк", file_path.name, f"{rows_read:,}", f"{rows_selected:,}")
        except Exception as error:
            failed_files.append(file_path.name)
            logger.exception("Ошибка чтения %s: %s", file_path.name, error)

    if not dataframes:
        logger.warning("Не удалось получить строки телеметрии с целевыми тегами.")
        return _empty_telemetry()

    result = pd.concat(dataframes, ignore_index=True, sort=False)
    logger.info("Загрузка скважины %s завершена.", well_id)
    logger.info("Всего прочитано строк: %s", f"{total_rows_read:,}")
    logger.info("Строк с целевыми тегами: %s", f"{total_rows_selected:,}")
    logger.info("Итоговый размер таблицы: %s", f"{len(result):,}")
    logger.info("Ошибок чтения файлов: %d", len(failed_files))
    return result


def load_operator_data(well_id: str, base_dir: Path = None) -> pd.DataFrame:
    base = Path(base_dir) if base_dir else Path(BASE_DIR)
    operator_file = base / OPERATOR_MANUFACTURER / str(well_id) / OPERATOR_FILE_NAME
    logger = setup_logger(str(well_id), "data_loader")

    if not operator_file.exists():
        logger.warning("Файл АРМИТС не найден: %s", operator_file)
        return pd.DataFrame()

    last_error = None
    for encoding in ("utf-8-sig", "cp1251", "utf-8"):
        try:
            df = pd.read_csv(
                operator_file, sep=";", encoding=encoding,
                dtype={"Дата_остановки": str, "Дата_пуска": str, "skw_id": str},
                low_memory=False,
            )
            missing = OPERATOR_REQUIRED_COLUMNS_SET - set(df.columns)
            if missing:
                raise ValueError(f"В файле АРМИТС отсутствуют колонки: {sorted(missing)}")
            logger.info("АРМИТС: загружено %d строк. Кодировка: %s", len(df), encoding)
            return df
        except Exception as error:
            last_error = error
            logger.debug("Ошибка чтения с кодировкой %s: %s", encoding, error)

    logger.error("Не удалось загрузить %s. Последняя ошибка: %s", operator_file, last_error)
    return pd.DataFrame()


def save_results(df: pd.DataFrame, well_id: str, output_dir: Path, filename: str) -> Path:
    ensure_dir(output_dir)
    output_path = Path(output_dir) / f"{well_id}_{filename}.csv"
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    return output_path
