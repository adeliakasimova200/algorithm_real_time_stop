
"""
Обнаружение остановок УЭЦН по телеметрии UNITEK.

Основные признаки:
- частота и нагрузка — определение рабочего состояния;
- ток двигателя — подтверждение остановки;
- давление и вибрация — параллельный анализ дополнительных признаков.

Зависание датчиков, при котором значения продолжают поступать,
но не меняются, в детекции остановок не используется.
"""

import logging

import numpy as np
import pandas as pd

from config import (
    WORKING_FREQ_MIN,
    ANCHOR_FREQ_THRESHOLD,
    ANCHOR_LOAD_THRESHOLD,
    USE_CURRENT_CONFIRMATION,
    USE_PRESSURE_CONFIRMATION,
    ANALYZE_VIBRATION,
)
from utils import setup_logger


# Коды тегов UNITEK
TAGS = {
    "frequency": ["4x010D"],
    "load": ["4x0109"],
    "current": ["4x010E", "4x0105", "4x0106", "4x0107"],
    "pressure": ["4x0129"],
    "vibration": ["4x011C", "4x011D", "4x0128", "4x0127", "4x0122"],
}


def _find_tag(alias, codes):
    """Проверяет, относится ли название тега к нужной группе."""
    alias = str(alias).strip().lower()
    return any(code.lower() in alias for code in codes)


def _prepare_data(df):
    """Подготавливает телеметрию к анализу."""
    required = {"dt", "alias", "value"}
    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"В телеметрии отсутствуют обязательные столбцы: {missing}"
        )

    data = df[["dt", "alias", "value"]].copy()

    data["dt"] = pd.to_datetime(
        data["dt"],
        errors="coerce",
        format="mixed",
    )
    data["value"] = pd.to_numeric(data["value"], errors="coerce")

    data = data.dropna(subset=["dt", "alias", "value"])

    if data.empty:
        return data

    data["alias"] = data["alias"].astype(str).str.strip()

    return data.sort_values("dt").reset_index(drop=True)


def _build_timeline(data):
    """
    Формирует временную таблицу показателей.

    Если несколько измерений одного тега имеют одинаковое время,
    для временной таблицы используется их медиана.
    Исходные данные при этом не изменяются.
    """
    if data.empty:
        return pd.DataFrame()

    groups = {
        name: data[
            data["alias"].apply(
                lambda alias: _find_tag(alias, codes)
            )
        ]
        for name, codes in TAGS.items()
    }

    frames = []

    for name, group in groups.items():
        if group.empty:
            continue

        values = (
            group.groupby("dt", as_index=False)["value"]
            .median()
            .rename(columns={"value": name})
        )
        frames.append(values)

    if not frames:
        return pd.DataFrame()

    timeline = frames[0]

    for frame in frames[1:]:
        timeline = timeline.merge(frame, on="dt", how="outer")

    return timeline.sort_values("dt").reset_index(drop=True)


def _estimate_working_state(timeline):
    """Определяет вероятное рабочее состояние по частоте и нагрузке."""
    result = timeline.copy()

    frequency = result.get(
        "frequency",
        pd.Series(np.nan, index=result.index),
    )
    load = result.get(
        "load",
        pd.Series(np.nan, index=result.index),
    )

    frequency_working = frequency >= WORKING_FREQ_MIN
    load_working = load >= ANCHOR_LOAD_THRESHOLD

    frequency_available = frequency.notna()
    load_available = load.notna()

    result["working_evidence"] = (
        frequency_working.astype(int)
        + load_working.astype(int)
    )

    result["working_state"] = "unknown"

    both_available = frequency_available & load_available

    result.loc[
        both_available & frequency_working & load_working,
        "working_state",
    ] = "working"

    result.loc[
        both_available & ~frequency_working & ~load_working,
        "working_state",
    ] = "not_working"

    result.loc[
        both_available
        & (frequency_working != load_working),
        "working_state",
    ] = "uncertain"

    # Если доступен только один из двух показателей,
    # используем его только как предварительную оценку.
    only_frequency = frequency_available & ~load_available
    only_load = load_available & ~frequency_available

    result.loc[
        only_frequency & frequency_working,
        "working_state",
    ] = "uncertain"

    result.loc[
        only_load & load_working,
        "working_state",
    ] = "uncertain"

    return result


def _analyze_confirmation_signals(timeline):
    """
    Анализирует ток, давление и вибрацию.

    Ток используется для подтверждения остановки.
    Давление и вибрация сохраняются как отдельные признаки
    для последующего сравнения на реальных данных.
    """
    result = timeline.copy()

    if "current" in result.columns:
        working_current = result.loc[
            result["working_state"] == "working",
            "current",
        ].dropna()

        if not working_current.empty:
            current_baseline = working_current.median()

            result["current_relative"] = (
                result["current"] / current_baseline
                if current_baseline > 0
                else np.nan
            )

            result["current_drop"] = (
                result["current_relative"] <= 0.1
            )
        else:
            result["current_relative"] = np.nan
            result["current_drop"] = False
    else:
        result["current_relative"] = np.nan
        result["current_drop"] = False

    # Давление анализируется отдельно, без заранее заданного порога.
    if "pressure" in result.columns:
        result["pressure_available"] = result["pressure"].notna()
    else:
        result["pressure_available"] = False

    # Вибрация анализируется отдельно, без заранее заданного порога.
    vibration_columns = [
        column
        for column in ["vibration"]
        if column in result.columns
    ]

    if vibration_columns:
        result["vibration_available"] = (
            result[vibration_columns].notna().any(axis=1)
        )
    else:
        result["vibration_available"] = False

    return result


def _detect_stop_candidates(timeline):
    """Выделяет кандидаты на остановку и неопределённые интервалы."""
    result = timeline.copy()

    result["stop_candidate"] = False
    result["stop_status"] = "unknown"

    not_working = result["working_state"] == "not_working"
    working = result["working_state"] == "working"

    if USE_CURRENT_CONFIRMATION:
        confirmed = not_working & result["current_drop"]
        result.loc[confirmed, "stop_candidate"] = True
        result.loc[confirmed, "stop_status"] = "confirmed_by_current"
    else:
        result.loc[not_working, "stop_status"] = "candidate"

    # При отсутствии подтверждения током не объявляем остановку.
    uncertain = (
        not_working
        & ~result["current_drop"]
    )

    result.loc[uncertain, "stop_status"] = "uncertain"

    result.loc[working, "stop_status"] = "working"

    # Давление и вибрация пока не меняют итоговый статус.
    # Их сравнительная информативность будет оценена отдельно.

    return result


def detect_stops(df, well_id="unknown"):
    """
    Основная функция обнаружения остановок.

    Возвращает временную таблицу с оценкой состояния оборудования
    и признаками, необходимыми для дальнейшего анализа.
    """
    logger = setup_logger(well_id, name="detector")

    try:
        data = _prepare_data(df)

        if data.empty:
            logger.warning("Нет пригодных данных для детекции.")
            return pd.DataFrame()

        timeline = _build_timeline(data)

        if timeline.empty:
            logger.warning("Не удалось сформировать временную таблицу.")
            return pd.DataFrame()

        timeline = _estimate_working_state(timeline)
        timeline = _analyze_confirmation_signals(timeline)
        timeline = _detect_stop_candidates(timeline)

        logger.info(
            "Анализ завершён. Всего временных точек: %s; "
            "кандидатов на остановку: %s.",
            len(timeline),
            int(timeline["stop_candidate"].sum()),
        )

        return timeline

    except Exception:
        logger.exception("Ошибка при обнаружении остановок.")
        raise
