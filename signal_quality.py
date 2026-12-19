
"""
Оценка качества сигналов UNITEK.

Для каждого датчика отдельно рассчитываются:
- количество измерений;
- количество пропусков;
- доля некорректных значений;
- частота измерений;
- медианный интервал;
- максимальный интервал;
- количество больших разрывов;
- доля повторяющихся значений;
- статистика распределения;
- количество дубликатов.

Постоянные значения не интерпретируются как отказ датчика.
"""

import numpy as np
import pandas as pd

from config import (
    GAP_THRESHOLD_FACTOR,
    GAP_THRESHOLD_MIN,
    GAP_THRESHOLD_MAX,
    GAP_ESTIMATION_MIN_SAMPLES,
)
from utils import setup_logger


def _empty_quality_report() -> pd.DataFrame:
    return pd.DataFrame()


def _calculate_tag_quality(
    group: pd.DataFrame,
    well_id: str,
    tag: str,
) -> dict:
    """Рассчитывает показатели качества одного тега."""

    group = group.sort_values("dt")

    values = pd.to_numeric(
        group["value"],
        errors="coerce",
    )

    valid_values = values.dropna()

    timestamps = (
        group.loc[group["dt"].notna(), "dt"]
        .drop_duplicates()
        .sort_values()
    )

    intervals = (
        timestamps.diff()
        .dt.total_seconds()
        .dropna()
    )

    intervals = intervals[intervals > 0]

    measurement_count = len(group)
    valid_count = len(valid_values)

    missing_count = int(values.isna().sum())

    duplicate_count = (
        int(group["is_duplicate"].sum())
        if "is_duplicate" in group.columns
        else 0
    )

    invalid_timestamp_count = (
        int(group["is_invalid_timestamp"].sum())
        if "is_invalid_timestamp" in group.columns
        else int(group["dt"].isna().sum())
    )

    if len(intervals) >= GAP_ESTIMATION_MIN_SAMPLES:
        median_interval = float(intervals.median())

        gap_threshold = min(
            GAP_THRESHOLD_MAX,
            max(
                GAP_THRESHOLD_MIN,
                median_interval * GAP_THRESHOLD_FACTOR,
            ),
        )

        large_gaps = intervals[
            intervals > gap_threshold
        ]

        max_gap = float(intervals.max())

        large_gap_count = len(large_gaps)

        large_gap_duration = float(
            (large_gaps - median_interval).sum()
        )

    elif len(intervals) > 0:
        median_interval = float(intervals.median())
        max_gap = float(intervals.max())

        gap_threshold = np.nan
        large_gap_count = np.nan
        large_gap_duration = np.nan

    else:
        median_interval = np.nan
        max_gap = np.nan
        gap_threshold = np.nan
        large_gap_count = np.nan
        large_gap_duration = np.nan

    # Доля наиболее часто встречающегося значения.
    # Это справочный показатель, а не критерий отказа.
    if valid_count:
        value_counts = valid_values.value_counts(
            dropna=True
        )

        constant_ratio_pct = (
            float(value_counts.iloc[0] / valid_count * 100)
        )

    else:
        constant_ratio_pct = np.nan

    if valid_count:
        minimum = float(valid_values.min())
        maximum = float(valid_values.max())
        mean = float(valid_values.mean())
        median = float(valid_values.median())
        std = float(valid_values.std())
        q25 = float(valid_values.quantile(0.25))
        q75 = float(valid_values.quantile(0.75))

        iqr = q75 - q25

        lower_bound = q25 - 1.5 * iqr
        upper_bound = q75 + 1.5 * iqr

        outlier_count = int(
            (
                (valid_values < lower_bound)
                | (valid_values > upper_bound)
            ).sum()
        )

        outlier_ratio_pct = (
            outlier_count / valid_count * 100
        )

    else:
        minimum = np.nan
        maximum = np.nan
        mean = np.nan
        median = np.nan
        std = np.nan
        q25 = np.nan
        q75 = np.nan
        outlier_count = 0
        outlier_ratio_pct = np.nan

    if len(timestamps):
        start_time = timestamps.min()
        end_time = timestamps.max()

    else:
        start_time = pd.NaT
        end_time = pd.NaT

    return {
        "well_id": str(well_id),
        "alias": tag,

        "measurement_count": measurement_count,
        "valid_count": valid_count,
        "missing_count": missing_count,
        "invalid_timestamp_count": invalid_timestamp_count,
        "duplicate_count": duplicate_count,

        "start_time": start_time,
        "end_time": end_time,

        "median_interval_sec": median_interval,
        "max_interval_sec": max_gap,
        "gap_threshold_sec": gap_threshold,
        "large_gap_count": large_gap_count,
        "large_gap_duration_sec": large_gap_duration,

        "constant_ratio_pct": constant_ratio_pct,

        "min": minimum,
        "max": maximum,
        "mean": mean,
        "median": median,
        "std": std,

        "outlier_count": outlier_count,
        "outlier_ratio_pct": outlier_ratio_pct,
    }


def analyze_signal_quality(
    df: pd.DataFrame,
    well_id: str = "unknown",
) -> pd.DataFrame:
    """
    Анализирует качество каждого сигнала отдельно.

    Принимает результат preprocess_telemetry().
    """

    logger = setup_logger(
        str(well_id),
        "signal_quality",
    )

    if df is None or df.empty:
        logger.warning(
            "Нет данных для анализа качества сигналов."
        )
        return _empty_quality_report()

    required = {
        "alias",
        "value",
        "dt",
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"Отсутствуют необходимые колонки: {sorted(missing)}"
        )

    results = []

    for tag, group in df.groupby(
        "alias",
        sort=False,
        observed=True,
    ):
        try:
            report = _calculate_tag_quality(
                group,
                well_id,
                tag,
            )

            results.append(report)

        except Exception:
            logger.exception(
                f"Ошибка анализа сигнала {tag}"
            )

    if not results:
        logger.warning(
            "Не удалось рассчитать показатели качества."
        )
        return _empty_quality_report()

    result = pd.DataFrame(results)

    result = result.sort_values(
        "alias",
        ignore_index=True,
    )

    logger.info(
        f"Анализ качества скважины {well_id} завершён."
    )

    logger.info(
        f"Проанализировано сигналов: {len(result)}"
    )

    logger.info(
        f"Всего измерений: "
        f"{result['measurement_count'].sum():,}"
    )

    logger.info(
        f"Всего дубликатов: "
        f"{result['duplicate_count'].sum():,}"
    )

    return result


# Совместимость со старым названием функции.
def calculate_signal_quality(
    df: pd.DataFrame,
    well_id: str = "unknown",
) -> pd.DataFrame:
    return analyze_signal_quality(df, well_id)


def save_signal_quality(
    quality_df: pd.DataFrame,
    output_path,
) -> None:
    """Сохраняет отчёт о качестве сигналов."""

    if quality_df is None or quality_df.empty:
        return

    quality_df.to_csv(
        output_path,
        index=False,
        encoding="utf-8-sig",
    )
