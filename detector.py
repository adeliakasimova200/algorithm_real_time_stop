
import logging
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = {"alias", "value", "dt"}

PRIMARY_TAGS = {
    "load": ["4x0109 Ped_load"],
    "frequency": ["4x010D F_out"],
    "power": [
        "4x0116 P_out_active",
        "4x012D Input_active_power",
        "4x012F Input_full_power",
    ],
}

CONFIRMATION_TAGS = {
    "current": [
        "4x010E I_out_fc",
        "4x0105 Ia",
        "4x0106 Ib",
        "4x0107 Ic",
    ],
    "pressure": [
        "4x0129 Pump_intake_pressure_kgs",
        "4x0610 Bottomhole pressure",
        "4x0602 Current pump head",
    ],
    "vibration": [
        "4x011C Vibration_X",
        "4x011D Vibration_Y",
        "4x0122 Vibration_XYZ",
        "4x0127 Vibration_XY",
        "4x0128 Vibration_Z",
    ],
}


def _clock_time(series):
    parsed = pd.to_datetime(series, errors="coerce", format="mixed")
    if isinstance(parsed.dtype, pd.DatetimeTZDtype):
        return parsed.dt.tz_localize(None)
    return parsed


def _otsu_threshold(values):
    """Оценка порога разделения распределения методом Отсу."""
    values = pd.Series(values).dropna().astype(float)

    if len(values) < 100 or values.nunique() < 2:
        return None, 0.0

    low, high = values.quantile([0.001, 0.999])
    if not np.isfinite(low) or not np.isfinite(high) or low >= high:
        return None, 0.0

    sample = values.clip(low, high).to_numpy()
    hist, edges = np.histogram(sample, bins=256)

    centers = (edges[:-1] + edges[1:]) / 2
    weights = hist.astype(float)
    total = weights.sum()

    if total == 0:
        return None, 0.0

    probabilities = weights / total
    cumulative = np.cumsum(probabilities)
    cumulative_mean = np.cumsum(probabilities * centers)
    global_mean = cumulative_mean[-1]

    denominator = cumulative * (1 - cumulative)
    numerator = (global_mean * cumulative - cumulative_mean) ** 2

    valid = denominator > 0
    if not valid.any():
        return None, 0.0

    between = np.zeros_like(denominator)
    between[valid] = numerator[valid] / denominator[valid]

    index = int(np.argmax(between))
    threshold = float((edges[index] + edges[index + 1]) / 2)

    total_variance = float(np.var(sample))
    separability = (
        float(between[index] / total_variance)
        if total_variance > 0 else 0.0
    )

    return threshold, separability


def _prepare_signal(data, alias, name):
    part = data.loc[
        data["alias"].eq(alias),
        ["dt", "value"],
    ].copy()

    part["value"] = pd.to_numeric(part["value"], errors="coerce")
    part = part.dropna(subset=["dt", "value"])
    part = part.sort_values("dt").drop_duplicates("dt", keep="last")

    if len(part) < 2:
        return None

    intervals = part["dt"].diff().dt.total_seconds().dropna()
    intervals = intervals[intervals > 0]

    if intervals.empty:
        return None

    median_interval = float(intervals.median())

    # Часовые и более редкие сигналы не используются
    # как оперативные признаки остановки.
    if median_interval > 300:
        return None

    threshold, separability = _otsu_threshold(part["value"])

    part = part.rename(columns={"value": name})

    return {
        "data": part[["dt", name]],
        "threshold": threshold,
        "separability": separability,
        "median_interval": median_interval,
    }


def detect_stops(df, well_id="unknown"):
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Отсутствуют колонки: {sorted(missing)}")

    if df.empty:
        return pd.DataFrame()

    data = df.copy()
    data["dt"] = _clock_time(data["dt"])
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    data = data.dropna(subset=["dt", "alias"])

    timeline = pd.DataFrame({
        "dt": sorted(data["dt"].drop_duplicates())
    })

    if timeline.empty:
        return timeline

    all_tags = {}
    for category, aliases in {
        **PRIMARY_TAGS,
        **CONFIRMATION_TAGS,
    }.items():
        for index, alias in enumerate(aliases, 1):
            all_tags[f"{category}_{index}"] = alias

    for name, alias in all_tags.items():
        prepared = _prepare_signal(data, alias, name)

        if prepared is None:
            timeline[name] = np.nan
            timeline[f"{name}_available"] = False
            timeline[f"{name}_low"] = pd.NA
            continue

        signal = prepared["data"].rename(columns={"dt": "source_dt"})

        timeline = pd.merge_asof(
            timeline.sort_values("dt"),
            signal.sort_values("source_dt"),
            left_on="dt",
            right_on="source_dt",
            direction="backward",
            tolerance=pd.Timedelta(
                seconds=max(60, prepared["median_interval"] * 3)
            ),
        )

        timeline[f"{name}_available"] = timeline[name].notna()

        threshold = prepared["threshold"]
        separability = prepared["separability"]

        # Слабое разделение распределения не превращаем
        # в подтверждённый режим.
        if threshold is not None and separability >= 0.6:
            timeline[f"{name}_low"] = (
                timeline[name] <= threshold
            )
        else:
            timeline[f"{name}_low"] = pd.NA

        timeline = timeline.drop(columns=["source_dt"], errors="ignore")

    primary_low = []
    primary_available = []

    for category, aliases in PRIMARY_TAGS.items():
        for index in range(1, len(aliases) + 1):
            name = f"{category}_{index}"
            primary_available.append(f"{name}_available")
            primary_low.append(f"{name}_low")

    for category in PRIMARY_TAGS:
        names = [
            f"{category}_{i}"
            for i in range(1, len(PRIMARY_TAGS[category]) + 1)
        ]
        available = [f"{name}_available" for name in names]
        low = [f"{name}_low" for name in names]

        timeline[f"{category}_available"] = timeline[available].any(axis=1)

        # Категория считается низкой только тогда, когда
        # доступные сигналы этой категории согласны между собой.
        timeline[f"{category}_low"] = pd.NA

        for idx in timeline.index:
            active = [
                timeline.at[idx, name]
                for name in low
                if pd.notna(timeline.at[idx, name])
                and bool(timeline.at[idx, f"{name.replace('_low', '')}_available"])
            ]

            if active:
                timeline.at[idx, f"{category}_low"] = all(active)

    timeline["primary_signal_count"] = timeline[
        [f"{category}_available" for category in PRIMARY_TAGS]
    ].sum(axis=1)

    timeline["confirmation_signal_count"] = timeline[
        [
            f"{category}_{i}_available"
            for category, aliases in CONFIRMATION_TAGS.items()
            for i in range(1, len(aliases) + 1)
        ]
    ].sum(axis=1)

    timeline["state"] = "unknown"

    timeline.loc[
        timeline["primary_signal_count"].eq(0),
        "state",
    ] = "telemetry_gap"

    categories = list(PRIMARY_TAGS)

    for idx in timeline.index:
        available = [
            category for category in categories
            if bool(timeline.at[idx, f"{category}_available"])
        ]

        if not available:
            continue

        decisions = [
            timeline.at[idx, f"{category}_low"]
            for category in available
        ]

        decisions = [x for x in decisions if pd.notna(x)]

        if not decisions:
            timeline.at[idx, "state"] = "uncertain"
            continue

        if all(decisions):
            timeline.at[idx, "state"] = "candidate"
        elif not any(decisions):
            timeline.at[idx, "state"] = "working"
        else:
            timeline.at[idx, "state"] = "uncertain"

    timeline["well_id"] = str(well_id)

    return timeline.sort_values("dt").reset_index(drop=True)


def detect_equipment_state(df, well_id="unknown"):
    return detect_stops(df, well_id)
