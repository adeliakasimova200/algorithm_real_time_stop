"""Подготовка и проверка телеметрии."""

"""
Предобработка и проверка телеметрии UNITEK.

Исходный формат:
dt, alias, value

Результат сохраняется в длинном формате:
dt, alias, value, is_duplicate

Дубликаты и пропущенные значения не удаляются автоматически.
"""

import pandas as pd

from config import TARGET_TAGS
from utils import setup_logger


REQUIRED_COLUMNS = ["dt", "alias", "value"]


def preprocess_telemetry(
    df: pd.DataFrame,
    well_id: str = "unknown",
) -> pd.DataFrame:
    """
    Проверяет и подготавливает телеметрию одной скважины.

    Args:
        df: Исходная таблица с колонками dt, alias, value.
        well_id: Идентификатор скважины.

    Returns:
        Подготовленная таблица в длинном формате.
    """

    logger = setup_logger(well_id, "preprocessor")

    if df is None or df.empty:
        logger.warning("Получена пустая таблица телеметрии.")
        return pd.DataFrame(
            columns=REQUIRED_COLUMNS + ["is_duplicate"]
        )

    # --------------------------------------------------------
    # 1. Проверка структуры
    # --------------------------------------------------------

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"В телеметрии отсутствуют обязательные столбцы: "
            f"{missing_columns}. "
            f"Получены столбцы: {list(df.columns)}"
        )

    data = df[REQUIRED_COLUMNS].copy()

    initial_rows = len(data)

    logger.info(
        f"Начало предобработки. Исходных строк: {initial_rows:,}"
    )

    # --------------------------------------------------------
    # 2. Обработка временных меток
    # --------------------------------------------------------

    data["dt"] = pd.to_datetime(
        data["dt"],
        errors="coerce",
        format="mixed",
    )

    invalid_dates = data["dt"].isna().sum()

    if invalid_dates:
        logger.warning(
            f"Строк с некорректным временем: {invalid_dates:,}. "
            f"Они будут исключены из временного ряда."
        )

        data = data.dropna(subset=["dt"]).copy()

    if data.empty:
        logger.error(
            "После проверки временных меток не осталось данных."
        )
        return pd.DataFrame(
            columns=REQUIRED_COLUMNS + ["is_duplicate"]
        )

    # Не переводим время в UTC и не меняем часовой пояс.
    # Сохраняем временную систему исходных данных.

    # --------------------------------------------------------
    # 3. Проверка alias
    # --------------------------------------------------------

    data["alias"] = data["alias"].astype("string").str.strip()

    missing_alias = data["alias"].isna() | data["alias"].eq("")

    if missing_alias.any():
        logger.warning(
            f"Строк без названия тега: {missing_alias.sum():,}. "
            f"Они будут исключены."
        )

        data = data.loc[~missing_alias].copy()

    if data.empty:
        logger.error("Не осталось строк с корректными alias.")
        return pd.DataFrame(
            columns=REQUIRED_COLUMNS + ["is_duplicate"]
        )

    # --------------------------------------------------------
    # 4. Фильтрация известных тегов
    # --------------------------------------------------------

    available_tags = set(data["alias"].dropna().unique())
    target_tags = set(TARGET_TAGS)

    unexpected_tags = available_tags - target_tags

    if unexpected_tags:
        logger.info(
            f"Тегов вне списка TARGET_TAGS: "
            f"{len(unexpected_tags)}. "
            f"Они не будут включены в результат."
        )

    data = data.loc[
        data["alias"].isin(TARGET_TAGS)
    ].copy()

    if data.empty:
        logger.warning(
            "В данных не найдено ни одного тега из TARGET_TAGS."
        )
        return pd.DataFrame(
            columns=REQUIRED_COLUMNS + ["is_duplicate"]
        )

    # --------------------------------------------------------
    # 5. Преобразование значений
    # --------------------------------------------------------

    data["value"] = pd.to_numeric(
        data["value"],
        errors="coerce",
    )

    invalid_values = data["value"].isna().sum()

    if invalid_values:
        logger.warning(
            f"Значений, которые не удалось преобразовать "
            f"в число: {invalid_values:,}. "
            f"Они сохранены как NaN."
        )

    # NaN не заменяем нулями:
    # отсутствие измерения не означает нулевое значение датчика.

    # --------------------------------------------------------
    # 6. Поиск дубликатов
    # --------------------------------------------------------

    duplicate_mask = data.duplicated(
        subset=["dt", "alias"],
        keep=False,
    )

    duplicate_count = duplicate_mask.sum()

    data["is_duplicate"] = duplicate_mask

    if duplicate_count:
        logger.warning(
            f"Обнаружено строк с повторяющимися "
            f"парами dt + alias: {duplicate_count:,}. "
            f"Дубликаты сохранены для дальнейшего анализа."
        )
    else:
        logger.info("Повторяющиеся пары dt + alias не обнаружены.")

    # --------------------------------------------------------
    # 7. Сортировка
    # --------------------------------------------------------

    try:
        data = data.sort_values(
            ["dt", "alias"],
            kind="stable",
        ).reset_index(drop=True)

    except TypeError as error:
        raise ValueError(
            "Не удалось отсортировать временные метки. "
            "Возможно, в данных смешаны временные метки "
            "с часовым поясом и без него. "
            "Необходимо отдельно проверить формат времени."
        ) from error

    # --------------------------------------------------------
    # 8. Контроль результата
    # --------------------------------------------------------

    present_tags = set(data["alias"].unique())
    missing_tags = target_tags - present_tags

    logger.info(
        f"После предобработки осталось строк: {len(data):,}"
    )

    logger.info(
        f"Обнаружено тегов: {len(present_tags)} "
        f"из {len(target_tags)} ожидаемых."
    )

    if missing_tags:
        logger.warning(
            f"Отсутствующие теги ({len(missing_tags)}): "
            f"{sorted(missing_tags)}"
        )

    logger.info("Предобработка телеметрии завершена.")

    return data
