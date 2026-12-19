
import pandas as pd


def extract_stop_events(timeline, well_id=None, min_event_points=1):
    required = {"dt", "state"}
    missing = required - set(timeline.columns)

    if missing:
        raise ValueError(f"Отсутствуют колонки: {sorted(missing)}")

    if timeline.empty:
        return pd.DataFrame()

    data = timeline.copy()
    data["dt"] = pd.to_datetime(data["dt"], errors="coerce")
    data = data.dropna(subset=["dt"]).sort_values("dt")

    data["is_stop"] = data["state"].eq("not_working")
    data["group"] = (
        data["is_stop"] != data["is_stop"].shift()
    ).cumsum()

    events = []

    for _, group in data.loc[data["is_stop"]].groupby("group"):
        if len(group) < min_event_points:
            continue

        start = group["dt"].iloc[0]
        end = group["dt"].iloc[-1]

        previous = data.loc[
            (data["dt"] < start) & data["state"].eq("working"),
            "dt",
        ]

        following = data.loc[
            (data["dt"] > end) & data["state"].eq("working"),
            "dt",
        ]

        events.append({
            "well_id": str(well_id) if well_id is not None else None,
            "stop_start": start,
            "stop_end": end,
            "last_confirmed_working": (
                previous.iloc[-1] if not previous.empty else pd.NaT
            ),
            "first_confirmed_working_after": (
                following.iloc[0] if not following.empty else pd.NaT
            ),
            "duration_observed_sec": (end - start).total_seconds(),
            "observation_count": len(group),
            "event_status": "confirmed_by_detector",
        })

    return pd.DataFrame(events)


def extract_events(timeline, well_id=None, min_event_points=1):
    return extract_stop_events(
        timeline,
        well_id,
        min_event_points,
    )
