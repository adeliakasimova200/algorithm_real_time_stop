
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = {"alias", "value", "dt"}

# Основные признаки. Каждый обрабатывается отдельно.
PRIMARY_TAGS = {
    "load": ["4x0109 Ped_load"],
    "frequency": [
        "4x010D F_out",
        "4x0114 F_turbine",
    ],
    "power": [
        "4x0116 P_out_active",
        "4x012D Input_active_power",
        "4x012F Input_full_power",
    ],
}

# Дополнительные признаки для независимой проверки.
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

# Максимальный возраст последнего измерения для его использования.
SIGNAL_TOLERANCE_SEC = 60


def _prepare_signal(
    df: pd.DataFrame,
    alias: str,
    name: str,
) -> pd.DataFrame:
    part = df.loc[
        df["alias"].eq(alias),
        ["dt", "value"],
    ].copy()

    if part.empty:
        return pd.DataFrame(
            columns=["dt", name, f"{name}_source_dt"]
        )

    part["dt"] = pd.to_datetime(
        part["dt"], utc=True, errors="coerce"
    )
    part["value"] = pd.to_numeric(
        part["value"], errors="coerce"
    )

    part = part.dropna(subset=["dt", "value"])
    part = part.sort_values("dt")
    part = part.drop_duplicates("dt", keep="last")

    part = part.rename(
        columns={
            "dt": f"{name}_source_dt",
            "value": name,
        }
    )

    return part


def _add_signal(
    timeline: pd.DataFrame,
    signal: pd.DataFrame,
    name: str,
) -> pd.DataFrame:
    if signal.empty:
        timeline[name] = np.nan
        timeline[f"{name}_source_dt"] = pd.NaT
        timeline[f"{name}_available"] = False
        timeline[f"{name}_age_sec"] = np.nan
        return timeline

    result = pd.merge_asof(
        timeline.sort_values("dt"),
        signal.sort_values(f"{name}_source_dt"),
        left_on="dt",
        right_on=f"{name}_source_dt",
        direction="backward",
        tolerance=pd.Timedelta(
            seconds=SIGNAL_TOLERANCE_SEC
        ),
    )

    result[f"{name}_age_sec"] = (
        result["dt"] - result[f"{name}_source_dt"]
    ).dt.total_seconds()

    result[f"{name}_available"] = (
        result[f"{name}_age_sec"].notna()
        & (
            result[f"{name}_age_sec"]
            <= SIGNAL_TOLERANCE_SEC
        )
    )

    return result


def _get_all_aliases() -> dict[str, str]:
    result = {}

    for category, aliases in PRIMARY_TAGS.items():
        for index, alias in enumerate(aliases, start=1):
            result[f"{category}_{index}"] = alias

    for category, aliases in CONFIRMATION_TAGS.items():
        for index, alias in enumerate(aliases, start=1):
            result[f"{category}_{index}"] = alias

    return result


def detect_stops(
    df: pd.DataFrame,
    well_id: str | int | None = None,
) -> pd.DataFrame:
    """
    Формирует временную шкалу признаков для исследования остановок.

    Не назначает остановку только по отсутствию данных.
    Не интерполирует значения и не заполняет пропуски.
    Не объединяет разные датчики в один сигнал.
    """

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(
            f"Отсутствуют обязательные колонки: {sorted(missing)}"
        )

    if df.empty:
        logger.warning("Скважина %s: нет данных", well_id)
        return pd.DataFrame()

    data = df.copy()

    data["dt"] = pd.to_datetime(
        data["dt"], utc=True, errors="coerce"
    )
    data["value"] = pd.to_numeric(
        data["value"], errors="coerce"
    )

    data = data.dropna(subset=["dt", "alias"])

    if data.empty:
        return pd.DataFrame()

    # Временная шкала строится по фактическим моментам измерений.
    timeline = (
        data[["dt"]]
        .drop_duplicates()
        .sort_values("dt")
        .reset_index(drop=True)
    )

    aliases = _get_all_aliases()
    present_aliases = set(data["alias"].unique())

    for name, alias in aliases.items():
        signal = _prepare_signal(data, alias, name)
        timeline = _add_signal(timeline, signal, name)

    # Доступность категорий основных признаков.
    for category in PRIMARY_TAGS:
        columns = [
            f"{category}_{i}_available"
            for i in range(1, len(PRIMARY_TAGS[category]) + 1)
        ]

        timeline[f"{category}_available"] = (
            timeline[columns].any(axis=1)
        )

    # Доступность дополнительных признаков.
    for category in CONFIRMATION_TAGS:
        columns = [
            f"{category}_{i}_available"
            for i in range(
                1, len(CONFIRMATION_TAGS[category]) + 1
            )
        ]

        timeline[f"{category}_available"] = (
            timeline[columns].any(axis=1)
        )

    # Сколько основных категорий доступно в каждый момент.
    primary_columns = [
        f"{category}_available"
        for category in PRIMARY_TAGS
    ]

    timeline["primary_signal_count"] = (
        timeline[primary_columns].sum(axis=1)
    )

    # Сколько дополнительных категорий доступно.
    confirmation_columns = [
        f"{category}_available"
        for category in CONFIRMATION_TAGS
    ]

    timeline["confirmation_signal_count"] = (
        timeline[confirmation_columns].sum(axis=1)
    )

    # Доступность конкретных исходных тегов для каждой скважины.
    for name, alias in aliases.items():
        timeline[f"{name}_tag_exists"] = (
            alias in present_aliases
        )

    # Пока не присваиваем рабочее/нерабочее состояние:
    # для этого необходимо экспериментально определить пороги.
    timeline["state"] = "unknown"

    timeline.loc[
        timeline["primary_signal_count"] > 0,
        "state",
    ] = "candidate_analysis"

    timeline.loc[
        timeline["primary_signal_count"].eq(0),
        "state",
    ] = "insufficient_primary_data"

    timeline["well_id"] = (
        str(well_id) if well_id is not None else None
    )

    logger.info(
        "Скважина %s: сформирована временная шкала, строк: %d",
        well_id,
        len(timeline),
    )

    logger.info(
        "Доступные основные признаки: %s",
        {
            category: bool(
                timeline[f"{category}_available"].any()
            )
            for category in PRIMARY_TAGS
        },
    )

    logger.info(
        "Доступные подтверждающие признаки: %s",
        {
            category: bool(
                timeline[f"{category}_available"].any()
            )
            for category in CONFIRMATION_TAGS
        },
    )

    return timeline.reset_index(drop=True)


def detect_equipment_state(
    df: pd.DataFrame,
    well_id: str | int | None = None,
) -> pd.DataFrame:
    return detect_stops(df, well_id)
