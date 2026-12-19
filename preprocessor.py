
"""
Предобработка телеметрии UNITEK.

Задачи:
- проверка структуры данных;
- проверка временных меток;
- преобразование измерений в числовой формат;
- сохранение device_id;
- выявление дубликатов;
- маркировка некорректных и пропущенных значений.

Важно:
- датчики не агрегируются;
- пропуски не заполняются;
- дубликаты не удаляются;
- временные метки UNITEK не переводятся в локальное время.
"""

import pandas as pd

from config import TARGET_TAGS
from utils import setup_logger


REQUIRED_COLUMNS = [
    "device_id",
    "alias",
    "value",
    "dt",
]


def _normalize_telemetry_datetime(series: pd.Series) -> pd.Series:
    """
    Проверяет временные метки телеметрии.

    Ожидается timezone-aware время.
    Если время без часового пояса, функция не назначает UTC
    автоматически, а сообщает об ошибке.
    """

    if isinstance(series.dtype, pd.DatetimeTZDtype):
        return series.dt.tz_convert("UTC")

    if pd.api.types.is_datetime64_dtype(series.dtype):
        raise ValueError(
            "Временные метки UNITEK не содержат часовой пояс. "
            "Автоматически назначать UTC небезопасно."
        )

    parsed = pd.to_datetime(
        series,
        format="mixed",
        errors="coerce",
        utc=False,
    )

    # Проверяем, что все корректные значения имеют часовой пояс.
    valid_mask = parsed.notna()

    if not valid_mask.any():
        return parsed

    if isinstance(parsed.dtype, pd.DatetimeTZDtype):
        return parsed.dt.tz_convert("UTC")

    if parsed.dtype == object:
        valid_values = parsed[valid_mask]

        for timestamp in valid_values:
            if timestamp.tzinfo is None or timestamp.utcoffset() is None:
                raise ValueError(
                    "Обнаружены временные метки без часового пояса. "
                    "Нельзя безопасно объединить их с UTC."
                )

        return pd.to_datetime(
            parsed,
            errors="coerce",
            utc=True,
        )

    raise ValueError(
        f"Неожиданный формат временных меток: {parsed.dtype}"
    )


def preprocess_telemetry(
    df: pd.DataFrame,
    well_id: str = "unknown",
) -> pd.DataFrame:
    """
    Предобрабатывает телеметрию одной скважины.

    Возвращает таблицу с исходными измерениями
    и диагностическими признаками.
    """

    logger = setup_logger(str(well_id), "preprocessor")

    if df is None or df.empty:
        logger.warning(
            "Получена пустая таблица телеметрии."
        )

        return pd.DataFrame(
            columns=REQUIRED_COLUMNS + [
                "is_duplicate",
                "is_invalid_timestamp",
                "is_missing_value",
                "is_invalid_value",
            ]
        )

    missing_columns = set(REQUIRED_COLUMNS) - set(df.columns)

    if missing_columns:
        raise ValueError(
            "В телеметрии отсутствуют обязательные колонки: "
            f"{sorted(missing_columns)}"
        )

    # Работаем с копией, чтобы не изменять исходную таблицу.
    result = df.copy()

    initial_rows = len(result)

    # --------------------------------------------------------
    # 1. Оставляем только целевые сигналы.
    # --------------------------------------------------------

    result["alias"] = result["alias"].astype("string")

    result = result[
        result["alias"].isin(TARGET_TAGS)
    ].copy()

    if result.empty:
        logger.warning(
            "После фильтрации не осталось целевых сигналов."
        )
        return result

    # --------------------------------------------------------
    # 2. Проверяем временные метки.
    # --------------------------------------------------------

    result["dt"] = _normalize_telemetry_datetime(
        result["dt"]
    )

    result["is_invalid_timestamp"] = (
        result["dt"].isna()
    )

    invalid_timestamps = int(
        result["is_invalid_timestamp"].sum()
    )

    # --------------------------------------------------------
    # 3. Преобразуем значения измерений в числа.
    # --------------------------------------------------------

    original_value = result["value"]

    numeric_value = pd.to_numeric(
        original_value,
        errors="coerce",
    )

    result["is_missing_value"] = (
        original_value.isna()
    )

    result["is_invalid_value"] = (
        original_value.notna()
        & numeric_value.isna()
    )

    result["value"] = numeric_value

    # --------------------------------------------------------
    # 4. Выявляем дубликаты.
    # --------------------------------------------------------

    # Дубликатом считаем повторное измерение одного и того
    # же тега одного устройства в одну временную метку.
    #
    # Все строки сохраняются.

    duplicate_subset = [
        "device_id",
        "alias",
        "dt",
    ]

    result["is_duplicate"] = result.duplicated(
        subset=duplicate_subset,
        keep=False,
    )

    duplicate_rows = int(
        result["is_duplicate"].sum()
    )

    # --------------------------------------------------------
    # 5. Сортируем данные.
    # --------------------------------------------------------

    result = result.sort_values(
        ["dt", "device_id", "alias"],
        kind="stable",
        na_position="last",
        ignore_index=True,
    )

    # --------------------------------------------------------
    # 6. Итоговая статистика.
    # --------------------------------------------------------

    logger.info(
        f"Предобработка скважины {well_id} завершена."
    )

    logger.info(
        f"Строк до обработки: {initial_rows:,}"
    )

    logger.info(
        f"Строк после фильтрации: {len(result):,}"
    )

    logger.info(
        f"Количество тегов: {result['alias'].nunique()}"
    )

    logger.info(
        f"Уникальных устройств: "
        f"{result['device_id'].nunique(dropna=True)}"
    )

    logger.info(
        f"Дубликатов: {duplicate_rows:,}"
    )

    logger.info(
        f"Некорректных временных меток: "
        f"{invalid_timestamps:,}"
    )

    logger.info(
        f"Пропущенных значений: "
        f"{int(result['is_missing_value'].sum()):,}"
    )

    logger.info(
        f"Некорректных числовых значений: "
        f"{int(result['is_invalid_value'].sum()):,}"
    )

    return result


# Совместимость со старым именем функции,
# если оно используется в других модулях.
def preprocess_data(
    df: pd.DataFrame,
    well_id: str = "unknown",
) -> pd.DataFrame:
    return preprocess_telemetry(df, well_id)
