
import pandas as pd

from config import MATCH_WINDOW_HOURS, OP_COL_STOP


def _parse_clock(value):
    if pd.isna(value):
        return pd.NaT

    try:
        timestamp = pd.Timestamp(value)
        if timestamp.tzinfo is not None:
            timestamp = timestamp.tz_localize(None)
        return timestamp
    except (ValueError, TypeError):
        return pd.NaT


def match_events(
    unitek_stops,
    operator_events,
    well_id="unknown",
    timezone_verified=None,
):
    if operator_events is None or operator_events.empty:
        return pd.DataFrame()

    if OP_COL_STOP not in operator_events.columns:
        raise ValueError(f"В АРМИТС отсутствует {OP_COL_STOP}")

    operators = operator_events.copy()
    stops = (
        unitek_stops.copy()
        if unitek_stops is not None
        else pd.DataFrame()
    )

    operators["operator_row_id"] = range(len(operators))
    operators["operator_stop_time_raw"] = (
        operators[OP_COL_STOP].astype("string")
    )
    operators["_operator_time"] = operators[OP_COL_STOP].map(_parse_clock)

    if stops.empty:
        operators["unitek_row_id"] = pd.NA
        operators["unitek_stop_start"] = pd.NaT
        operators["time_difference_hours"] = pd.NA
        operators["match_status"] = "no_unitek_stops"
        return operators.drop(columns="_operator_time")

    if "stop_start" not in stops.columns:
        raise ValueError("В UNITEK отсутствует stop_start")

    stops["_unitek_time"] = stops["stop_start"].map(_parse_clock)
    stops = stops.dropna(subset=["_unitek_time"]).copy()
    stops["unitek_row_id"] = range(len(stops))

    window = pd.Timedelta(hours=MATCH_WINDOW_HOURS)
    records = []

    for _, operator in operators.iterrows():
        operator_time = operator["_operator_time"]

        if pd.isna(operator_time):
            record = operator.drop(labels=["_operator_time"]).to_dict()
            record.update({
                "unitek_row_id": pd.NA,
                "unitek_stop_start": pd.NaT,
                "time_difference_hours": pd.NA,
                "match_status": "invalid_operator_datetime",
            })
            records.append(record)
            continue

        candidates = stops.loc[
            stops["_unitek_time"].between(
                operator_time - window,
                operator_time + window,
            )
        ]

        if candidates.empty:
            record = operator.drop(labels=["_operator_time"]).to_dict()
            record.update({
                "unitek_row_id": pd.NA,
                "unitek_row_id": pd.NA,
                "unitek_stop_start": pd.NaT,
                "time_difference_hours": pd.NA,
                "match_status": "no_match",
            })
            records.append(record)
            continue

        for _, stop in candidates.iterrows():
            record = operator.drop(labels=["_operator_time"]).to_dict()

            for column, value in stop.items():
                if column not in {"_unitek_time"}:
                    record[column] = value

            record["unitek_stop_start"] = stop["_unitek_time"]
            record["time_difference_hours"] = (
                stop["_unitek_time"] - operator_time
            ).total_seconds() / 3600
            record["match_status"] = "matched"

            records.append(record)

    return pd.DataFrame(records)


def match_stops_with_operator(
    unitek_stops,
    operator_events,
    well_id="unknown",
    timezone_verified=None,
):
    return match_events(
        unitek_stops,
        operator_events,
        well_id,
    )
