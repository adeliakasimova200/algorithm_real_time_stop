"""
Загрузка и объединение CSV/Parquet файлов телеметрии и операторских данных.
"""

import pandas as pd
from pathlib import Path

from config import BASE_DIR, MANUFACTURER, OPERATOR_MANUFACTURER
from utils import setup_logger, ensure_dir


def load_telemetry(well_id: str, base_dir: Path = None) -> pd.DataFrame:
    """
    Загружает все CSV/Parquet файлы телеметрии для скважины и объединяет их.

    Args:
        well_id: ID скважины.
        base_dir: Корневая директория данных (по умолчанию из config).

    Returns:
        DataFrame с объединённой телеметрией (столбцы: dt, alias, value).
    """
    base = base_dir or BASE_DIR
    telemetry_dir = base / MANUFACTURER / well_id
    csv_dir = telemetry_dir / 'csv_files'

    logger = setup_logger(well_id, 'data_loader')

    if not csv_dir.exists():
        logger.warning(f'Директория не найдена: {csv_dir}')
        return pd.DataFrame()

    csv_files = sorted(csv_dir.glob('*.csv'))
    parquet_files = sorted(telemetry_dir.glob('*.parquet'))

    all_files = csv_files + parquet_files
    if not all_files:
        logger.warning(f'Файлы не найдены в: {csv_dir} и {telemetry_dir}')
        return pd.DataFrame()

    logger.info(f'Найдено {len(all_files)} файлов телеметрии')

    dfs = []
    for f in all_files:
        try:
            if f.suffix == '.csv':
                df = pd.read_csv(f)
            else:
                df = pd.read_parquet(f)
            dfs.append(df)
            logger.debug(f'  Загружен: {f.name} ({len(df)} строк)')
        except Exception as e:
            logger.error(f'Ошибка загрузки {f.name}: {e}')

    if not dfs:
        return pd.DataFrame()

    df_all = pd.concat(dfs, ignore_index=True)
    logger.info(f'Объединено {len(df_all):,} строк телеметрии')

    return df_all


def load_operator_data(well_id: str, base_dir: Path = None) -> pd.DataFrame:
    """
    Загружает операторские данные (Простои.csv) для скважины.

    Args:
        well_id: ID скважины.
        base_dir: Корневая директория данных.

    Returns:
        DataFrame с операторскими событиями.
    """
    base = base_dir or BASE_DIR
    operator_dir = base / OPERATOR_MANUFACTURER / well_id
    operator_file = operator_dir / 'Простои.csv'

    logger = setup_logger(well_id, 'data_loader')

    if not operator_file.exists():
        logger.warning(f'Файл оператора не найден: {operator_file}')
        return pd.DataFrame()

    # Пробуем разные разделители
    for sep in [';', ',', None]:
        try:
            df_ops = pd.read_csv(
                operator_file,
                sep=sep if sep else None,
                engine='python',
                on_bad_lines='warn'
            )
            logger.info(f'Файл оператора загружен ({len(df_ops)} строк, разделитель: {sep or "auto"})')
            return df_ops
        except Exception as e:
            logger.debug(f'Попытка с разделителем {sep} не удалась: {e}')
            continue

    logger.error('Не удалось загрузить файл оператора')
    return pd.DataFrame()


def save_results(df: pd.DataFrame, well_id: str, output_dir: Path, filename: str) -> Path:
    """
    Сохраняет DataFrame в CSV-файл.

    Args:
        df: DataFrame для сохранения.
        well_id: ID скважины.
        output_dir: Директория для сохранения.
        filename: Имя файла.

    Returns:
        Путь к сохранённому файлу.
    """
    ensure_dir(output_dir)
    output_path = output_dir / f'{well_id}_{filename}.csv'
    df.to_csv(output_path, index=False, encoding='utf-8-sig')
    return output_path
