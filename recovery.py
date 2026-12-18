"""Анализ пропусков и неоднозначных остановок."""

"""
Анализ попыток восстановления работы УЭЦН.

Близкие остановки могут относиться к одной попытке восстановления.
Отдельные события не удаляются: для каждого сохраняется исходная запись
и добавляется идентификатор группы восстановления.
"""

import pandas as pd

from config import MERGE_LONG_FACTOR, MERGE_LONG_MIN
from utils import setup_logger


def _prepare_stops(df):
    """Проверяет и подготавливает таблицу обнаруженных остановок."""
    required = {"stop_start", "stop_end"}
    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"В таблице остановок отсутствуют столбцы: {missing}. "
            "Ожидаются stop_start и stop_end."
        )

    result = df.copy()

    result["stop_start"] = pd.to_datetime(
        result["stop_start"],
        errors="coerce",
        format="mixed",
    )
    result["stop_end"] = pd.to_datetime(
        result["stop_end"],
        errors="coerce",
        format="mixed",
    )

    invalid = (
        result["stop_start"].isna()
        | result["stop_end"].isna()
        | (result["stop_end"] < result["stop_start"])
    )

    if invalid.any():
        raise ValueError(
            f"Обнаружено некорректных интервалов остановки: "
            f"{int(invalid.sum())}."
        )

    result = result.sort_values("stop_start").reset_index(drop=True)

    return result


def _calculate_working_intervals(stops):
    """
    Рассчитывает интервалы работы между остановками.

    Интервал — время от окончания одной остановки
    до начала следующей.
    """
    if len(stops) < 2:
        return pd.Series(dtype="float64")

    working_intervals = (
        stops["stop_start"].iloc[1:].reset_index(drop=True)
        - stops["stop_end"].iloc[:-1].reset_index(drop=True)
    ).dt.total_seconds() / 60

    # Отрицательные интервалы означают пересечение событий.
    # Они не используются для оценки медианного времени работы.
    return working_intervals[working_intervals >= 0]


def analyze_recovery(df, well_id="unknown"):
    """
    Объединяет близкие остановки в группы попыток восстановления.

    Правило:
    - рассчитывается медианное время работы между остановками;
    - определяется порог объединения;
    - если время работы между соседними остановками не превышает
      порог, они относятся к одной группе;
    - исходные остановки сохраняются.

    Возвращает таблицу с дополнительными столбцами:
    recovery_group_id, working_interval_min,
    recovery_threshold_min, is_recovery_attempt.
    """
    logger = setup_logger(well_id, name="recovery")

    if df is None or df.empty:
        logger.warning("Нет остановок для анализа восстановления.")
        return pd.DataFrame()

    stops = _prepare_stops(df)

    if stops.empty:
        return stops

    working_intervals = _calculate_working_intervals(stops)

    if working_intervals.empty:
        median_working_min = None
        threshold_min = None
    else:
        median_working_min = float(working_intervals.median())

        threshold_min = max(
            float(MERGE_LONG_MIN),
            median_working_min * float(MERGE_LONG_FACTOR),
        )

    stops["working_interval_min"] = pd.NA
    stops["recovery_group_id"] = 1
    stops["recovery_threshold_min"] = threshold_min
    stops["is_recovery_attempt"] = False

    if len(stops) > 1:
        intervals = (
            stops["stop_start"].iloc[1:].reset_index(drop=True)
            - stops["stop_end"].iloc[:-1].reset_index(drop=True)
        ).dt.total_seconds() / 60

        stops.loc[1:, "working_interval_min"] = intervals.to_numpy()

        group_ids = []
        current_group = 1

        for interval in intervals:
            if (
                threshold_min is not None
                and interval >= 0
                and interval <= threshold_min
            ):
                # Короткий период работы: вероятна новая попытка
                # восстановления в рамках той же группы.
                pass
            else:
                current_group += 1

            group_ids.append(current_group)

        stops.loc[1:, "recovery_group_id"] = group_ids

        stops["is_recovery_attempt"] = (
            stops.groupby("recovery_group_id")[
                "recovery_group_id"
            ].transform("size") > 1
        )

    logger.info(
        "Анализ восстановления завершён. Остановок: %s; "
        "групп восстановления: %s; медианное время работы: %s мин; "
        "порог объединения: %s мин.",
        len(stops),
        stops["recovery_group_id"].nunique(),
        median_working_min,
        threshold_min,
    )

    return stops
