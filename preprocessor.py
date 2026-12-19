
import logging
import pandas as pd

import config

TARGET_TAGS = getattr(
    config,
    "TARGET_TAGS",
    getattr(config, "ALL_NUMERIC_TAGS", None),
)

if TARGET_TAGS is None:
    raise ImportError(
        "В config.py не найден TARGET_TAGS или ALL_NUMERIC_TAGS"
    )

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = ["device_id", "alias", "value", "dt"]


def _normalize_telemetry_datetime(series):
    """Сохраняет часы как записаны, не переводя время в UTC."""
    parsed = pd.to_datetime(series, errors="coerce", format="mixed")

    if isinstance(parsed.dtype, pd.DatetimeTZDtype):
        return parsed.dt.tz_localize(None)

    if parsed.dtype == object:
        def remove_timezone(value):
            if pd.isna(value):
                return pd.NaT
            timestamp = pd.Timestamp(value)
            if timestamp.tzinfo is not None:
                timestamp = timestamp.tz_localize(None)
            return timestamp

        return parsed.map(remove_timezone)

    return parsed


def preprocess_telemetry(df, well_id="unknown"):
    if df is None or df.empty:
        return pd.DataFrame()

    missing = set(REQUIRED_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"Отсутствуют колонки: {sorted(missing)}")

    result = df.copy()

    result["dt"] = _normalize_telemetry_datetime(result["dt"])
    result["value"] = pd.to_numeric(result["value"], errors="coerce")

    result["is_invalid_timestamp"] = result["dt"].isna()
    result["is_missing_value"] = result["value"].isna()
    result["is_invalid_value"] = (
        result["value"].notna()
        & ~result["value"].map(lambda x: pd.notna(x))
    )

    result = result.loc[
        result["alias"].isin(TARGET_TAGS)
    ].copy()

    result["is_duplicate"] = result.duplicated(
        subset=["device_id", "alias", "dt"],
        keep="first",
    )

    result = result.sort_values(
        ["dt", "device_id", "alias"],
        kind="stable",
    ).reset_index(drop=True)

    logger.info(
        "Скважина %s: предобработка завершена, строк: %d",
        well_id,
        len(result),
    )

    return result


def preprocess_data(df, well_id="unknown"):
    return preprocess_telemetry(df, well_id)
