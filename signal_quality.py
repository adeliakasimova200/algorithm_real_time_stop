
"""
Оценка качества сигналов телеметрии UNITEK.

Проверяются:
- наличие тегов;
- пропуски и интервалы между измерениями;
- постоянные значения;
- выбросы;
- основные статистические характеристики.

Результат — отдельная строка для каждого тега.
"""

import numpy as np
import pandas as pd

from config import TARGET_TAGS
from utils import setup_logger


def analyze_signal_quality(
    df: pd.DataFrame,
    well_id: str = "unknown",
) -> pd.DataFrame:
    """
    Анализирует качество телеметрии по каждому тегу.

    Ожидаемые столбцы:
    dt, alias, value

    Args:
        df: Подготовленная или исходная телеметрия.
        well_id: Идентификатор скважины.

    Returns:
        Таблица с показателями качества сигналов.
    """

    logger = setup_logger(well_id, "signal_quality")

    if df is None or df.empty:
        logger.warning("Нет данных для оценки качества сигналов.")
        return pd.DataFrame()

    required = {"dt", "alias", "value"}
    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"Для оценки качества отсутствуют столбцы: {sorted(missing)}"
        )

    data = df[["dt", "alias", "value"]].copy()

    data["dt"] = pd.to_datetime(
        data["dt"],
        errors="coerce",
        format="mixed",
    )

    data["value"] = pd.to_numeric(
        data["value"],
        errors="coerce",
    )

    data = data.dropna(subset=["dt", "alias"])

    if data.empty:
        logger.warning("Нет корректных временных меток.")
        return pd.DataFrame()

    results = []

    for tag in TARGET_TAGS:
        tag_data = data.loc[
            data["alias"] == tag,
            ["dt", "value"],
        ].copy()

        total_rows = len(tag_data)

        if total_rows == 0:
            results.append({
                "alias": tag,
                "status": "missing",
                "points": 0,
                "missing_values": None,
                "constant_ratio_pct": None,
                "outliers_pct": None,
                "median_interval_min": None,
                "max_gap_min": None,
                "large_gaps": None,
                "min": None,
                "median": None,
                "max": None,
                "std": None,
            })
            continue

        tag_data = tag_data.sort_values("dt")

        values = tag_data["value"]
        valid_values = values.dropna()

        missing_values = int(values.isna().sum())

        if valid_values.empty:
            results.append({
                "alias": tag,
                "status": "no_valid_values",
                "points": total_rows,
                "missing_values": missing_values,
                "constant_ratio_pct": None,
                "outliers_pct": None,
                "median_interval_min": None,
                "max_gap_min": None,
                "large_gaps": None,
                "min": None,
                "median": None,
                "max": None,
                "std": None,
            })
            continue

        # ----------------------------------------------------
        # Интервалы между измерениями
        # ----------------------------------------------------

        intervals = (
            tag_data["dt"]
            .drop_duplicates()
            .sort_values()
            .diff()
            .dt.total_seconds()
            .div(60)
            .dropna()
        )

        median_interval = (
            float(intervals.median())
            if not intervals.empty
            else None
        )

        max_gap = (
            float(intervals.max())
            if not intervals.empty
            else None
        )

        large_gaps = None

        if not intervals.empty and median_interval is not None:
            if median_interval > 0:
                gap_limit = max(5.0, median_interval * 3)
                large_gaps = int((intervals > gap_limit).sum())

        # ----------------------------------------------------
        # Постоянные значения
        # ----------------------------------------------------

        value_counts = valid_values.value_counts(normalize=True)

        constant_ratio = (
            float(value_counts.iloc[0] * 100)
            if not value_counts.empty
            else None
        )

        # ----------------------------------------------------
        # Выбросы по межквартильному размаху
        # ----------------------------------------------------

        q1 = valid_values.quantile(0.25)
        q3 = valid_values.quantile(0.75)

        iqr = q3 - q1

        if iqr > 0:
            lower_bound = q1 - 1.5 * iqr
            upper_bound = q3 + 1.5 * iqr

            outlier_count = int(
                (
                    (valid_values < lower_bound)
                    | (valid_values > upper_bound)
                ).sum()
            )

            outliers_pct = (
                outlier_count / len(valid_values) * 100
            )
        else:
            outliers_pct = 0.0

        # ----------------------------------------------------
        # Статистика
        # ----------------------------------------------------

        results.append({
            "alias": tag,
            "status": "available",
            "points": total_rows,
            "missing_values": missing_values,
            "constant_ratio_pct": round(constant_ratio, 3),
            "outliers_pct": round(outliers_pct, 3),
            "median_interval_min": (
                round(median_interval, 3)
                if median_interval is not None
                else None
            ),
            "max_gap_min": (
                round(max_gap, 3)
                if max_gap is not None
                else None
            ),
            "large_gaps": large_gaps,
            "min": float(valid_values.min()),
            "median": float(valid_values.median()),
            "max": float(valid_values.max()),
            "std": float(valid_values.std())
            if len(valid_values) > 1
            else 0.0,
        })

    result = pd.DataFrame(results)

    available_count = int(
        (result["status"] == "available").sum()
    )

    missing_count = int(
        (result["status"] == "missing").sum()
    )

    logger.info(
        f"Оценка качества завершена. "
        f"Доступно тегов: {available_count}; "
        f"отсутствует тегов: {missing_count}."
    )

    return result
