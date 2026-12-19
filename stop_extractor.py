
from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = {"dt", "state"}

DEFAULT_MIN_EVENT_POINTS = 1


def extract_stop_events(
    timeline: pd.DataFrame,
    well_id: str | int | None = None,
    min_event_points: int = DEFAULT_MIN_EVENT_POINTS,
) -> pd.DataFrame:
    """
    Извлекает предварительные интервалы остановок.

    Важно:
    - telemetry_gap не считается остановкой;
    - uncertain и unknown не считаются подтверждением остановки;
    - короткие события сохраняются;
    - точное время остановки не выдумывается.
    """

    missing = REQUIRED_COLUMNS - set(timeline.columns)
    if missing:
        raise ValueError(
            f"Отсутствуют обязательные колонки: {sorted(missing)}"
        )

    if timeline.empty:
        return pd.DataFrame()

    data = timeline.copy()

    data["dt"] = pd.to_datetime(
        data["dt"], utc=True, errors="coerce"
    )

    data = (
        data.dropna(subset=["dt"])
        .sort_values("dt")
        .reset_index(drop=True)
    )

    if data.empty:
        return pd.DataFrame()

    # Извлекаем только состояния, которые детектор уже
    # однозначно классифицировал как нерабочие.
    # candidate_analysis не считается остановкой.
    data["is_stop"] = data["state"].eq("not_working")

    # Каждое неопределённое состояние или пропуск телеметрии
    # разрывает последовательность подтверждённых состояний.
    data["event_group"] = (
        data["is_stop"] != data["is_stop"].shift()
    ).cumsum()

    events = []

    for _, group in data[data["is_stop"]].groupby(
        "event_group",
        sort=True,
    ):
        if len(group) < min_event_points:
            continue

        start = group["dt"].iloc[0]
        end = group["dt"].iloc[-1]

        previous = data.loc[data["dt"] < start]
        following = data.loc[data["dt"] > end]

        last_working = previous.loc[
            previous["state"].eq("working"), "dt"
        ]

        first_working = following.loc[
            following["state"].eq("working"), "dt"
        ]

        events.append({
            "well_id": (
                str(well_id)
                if well_id is not None
                else group.get("well_id", pd.Series([None])).iloc[0]
            ),
            "stop_start": start,
            "stop_end": end,
            "last_confirmed_working": (
                last_working.iloc[-1]
                if not last_working.empty
                else pd.NaT
            ),
            "first_confirmed_working_after": (
                first_working.iloc[0]
                if not first_working.empty
                else pd.NaT
            ),
            "duration_observed_sec": (
                end - start
            ).total_seconds(),
            "observation_count": len(group),
            "event_status": "preliminary",
            "time_boundary_status": "observed_boundaries",
        })

    result = pd.DataFrame(events)

    logger.info(
        "Скважина %s: извлечено предварительных остановок: %d",
        well_id,
        len(result),
    )

    return result


def extract_events(
    timeline: pd.DataFrame,
    well_id: str | int | None = None,
) -> pd.DataFrame:
    """Совместимость для вызова из других модулей."""

    return extract_stop_events(timeline, well_id)
