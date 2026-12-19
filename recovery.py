
from __future__ import annotations

import logging

import pandas as pd

from config import MERGE_LONG_FACTOR, MERGE_LONG_MIN
from utils import setup_logger


def _prepare_stops(df: pd.DataFrame) -> pd.DataFrame:
    """Проверяет и подготавливает интервалы остановок."""

    required = {"stop_start", "stop_end"}
    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"Отсутствуют обязательные столбцы: {sorted(missing)}"
        )

    result = df.copy()

    result["stop_start"] = pd.to_datetime(
        result["stop_start"], utc=True, errors="coerce"
    )
    result["stop_end"] = pd.to_datetime(
        result["stop_end"], utc=True, errors="coerce"
    )

    invalid = (
        result["stop_start"].isna()
        | result["stop_end"].isna()
        | (result["stop_end"] < result["stop_start"])
    )

    if invalid.any():
        raise ValueError(
            f"Некорректных интервалов: {int(invalid.sum())}"
        )

    result = result.sort_values(
        "stop_start"
    ).reset_index(drop=True)

    # Сохраняем исходный идентификатор события.
    if "event_id" not in result.columns:
        result["event_id"] = [
            f"event_{i + 1}" for i in range(len(result))
        ]

    return result


def _calculate_working_intervals(
    stops: pd.DataFrame,
) -> pd.Series:
    """Рассчитывает время между соседними остановками в минутах."""

    if len(stops) < 2:
        return pd.Series(dtype="float64")

    intervals = (
        stops["stop_start"].iloc[1:].reset_index(drop=True)
        - stops["stop_end"].iloc[:-1].reset_index(drop=True)
    ).dt.total_seconds() / 60

    return intervals[intervals >= 0]


def analyze_recovery(
    df: pd.DataFrame,
    well_id: str | int = "unknown",
) -> pd.DataFrame:
    """
    Группирует близкие остановки в возможные попытки восстановления.

    Исходные события не удаляются и не объединяются физически.

    Короткий интервал работы между остановками рассматривается
    только как признак возможной попытки восстановления.
    """

    logger = setup_logger(well_id, name="recovery")

    if df is None or df.empty:
        logger.warning("Нет остановок для анализа восстановления.")
        return pd.DataFrame()

    stops = _prepare_stops(df)

    if stops.empty:
        return stops

    intervals = _calculate_working_intervals(stops)

    if intervals.empty:
        median_working_min = None
        threshold_min = None
    else:
        median_working_min = float(intervals.median())
        threshold_min = max(
            float(MERGE_LONG_MIN),
            median_working_min * float(MERGE_LONG_FACTOR),
        )

    stops["working_interval_min"] = pd.NA
    stops["recovery_group_id"] = 1
    stops["recovery_threshold_min"] = threshold_min
    stops["is_recovery_attempt"] = False
    stops["recovery_status"] = "single_event"

    if len(stops) > 1:
        all_intervals = (
            stops["stop_start"].iloc[1:].reset_index(drop=True)
            - stops["stop_end"].iloc[:-1].reset_index(drop=True)
        ).dt.total_seconds() / 60

        stops.loc[
            1:, "working_interval_min"
        ] = all_intervals.to_numpy()

        group_ids = [1]
        current_group = 1

        for interval in all_intervals:
            if (
                threshold_min is not None
                and pd.notna(interval)
                and 0 <= interval <= threshold_min
            ):
                # Возможная повторная остановка после короткой работы.
                pass
            else:
                current_group += 1

            group_ids.append(current_group)

        stops["recovery_group_id"] = group_ids

        group_sizes = stops.groupby(
            "recovery_group_id"
        )["event_id"].transform("size")

        stops["is_recovery_attempt"] = group_sizes > 1

        stops.loc[
            stops["is_recovery_attempt"],
            "recovery_status",
        ] = "possible_recovery_attempt"

    logger.info(
        "Анализ восстановления завершён. "
        "Событий: %d; групп: %d; медианный интервал: %s; "
        "порог: %s мин.",
        len(stops),
        stops["recovery_group_id"].nunique(),
        median_working_min,
        threshold_min,
    )

    return stops


def group_recovery_attempts(
    df: pd.DataFrame,
    well_id: str | int = "unknown",
) -> pd.DataFrame:
    """Альтернативное имя функции для совместимости."""

    return analyze_recovery(df, well_id)
