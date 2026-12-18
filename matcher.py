"""Сопоставление с событиями АРМИТС."""

"""
Сопоставление остановок UNITEK с событиями АРМИТС.

Для каждой записи АРМИТС ищутся все остановки UNITEK
в заданном временном окне.

Сопоставление один к одному не применяется.
Исходные записи обоих источников сохраняются.
"""

import logging

import pandas as pd

from config import MATCH_WINDOW_HOURS, OP_COL_STOP
from utils import setup_logger


def _prepare_unitek_stops(df):
    """Подготавливает таблицу остановок UNITEK."""
    if df is None or df.empty:
        return pd.DataFrame()

    required = {"stop_start"}
    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"В таблице UNITEK отсутствуют столбцы: {missing}. "
            "Ожидается столбец stop_start."
        )

    result = df.copy()

    result["stop_start"] = pd.to_datetime(
        result["stop_start"],
        errors="coerce",
        format="mixed",
    )

    invalid = result["stop_start"].isna()

    if invalid.any():
        logging.warning(
            "Исключено остановок UNITEK с некорректным временем: %s",
            int(invalid.sum()),
        )

    result = result.loc[~invalid].copy()
    result = result.sort_values("stop_start").reset_index(drop=True)

    # Сохраняем исходный номер строки для идентификации события,
    # если отдельного ID в таблице пока нет.
    result["unitek_row_id"] = range(len(result))

    return result


def _prepare_operator_events(df):
    """Подготавливает исходные записи АРМИТС."""
    if df is None or df.empty:
        return pd.DataFrame()

    if OP_COL_STOP not in df.columns:
        raise ValueError(
            f"В таблице АРМИТС отсутствует столбец "
            f"'{OP_COL_STOP}'. Доступные столбцы: {list(df.columns)}"
        )

    result = df.copy()

    result[OP_COL_STOP] = pd.to_datetime(
        result[OP_COL_STOP],
        errors="coerce",
        format="mixed",
    )

    invalid = result[OP_COL_STOP].isna()

    if invalid.any():
        logging.warning(
            "Исключено записей АРМИТС с некорректной датой: %s",
            int(invalid.sum()),
        )

    result = result.loc[~invalid].copy()
    result = result.reset_index(drop=True)

    # Временный технический идентификатор строки.
    # Он не заменяет настоящий ID события АРМИТС.
    result["operator_row_id"] = range(len(result))

    return result


def match_events(
    unitek_stops,
    operator_events,
    well_id="unknown",
):
    """
    Сопоставляет остановки UNITEK с событиями АРМИТС.

    Для каждой записи АРМИТС ищутся все остановки UNITEK
    в окне ± MATCH_WINDOW_HOURS.

    Возвращает таблицу:
    - одна строка на каждую подходящую пару;
    - если совпадений нет, запись АРМИТС всё равно сохраняется;
    - исходные столбцы обоих источников не удаляются.

    Временные зоны не преобразуются автоматически.
    При несовместимых форматах времени функция выдаст ошибку.
    """
    logger = setup_logger(well_id, name="matcher")

    stops = _prepare_unitek_stops(unitek_stops)
    events = _prepare_operator_events(operator_events)

    if events.empty:
        logger.warning("Нет пригодных записей АРМИТС для сопоставления.")
        return pd.DataFrame()

    if stops.empty:
        logger.warning(
            "Нет пригодных остановок UNITEK. "
            "Возвращаются записи АРМИТС без сопоставлений."
        )

        result = events.copy()
        result["unitek_row_id"] = pd.NA
        result["unitek_stop_start"] = pd.NaT
        result["time_difference_hours"] = pd.NA
        result["match_status"] = "no_unitek_stops"

        return result

    # Проверяем совместимость временных меток.
    operator_time = events[OP_COL_STOP]
    unitek_time = stops["stop_start"]

    try:
        window = pd.Timedelta(hours=MATCH_WINDOW_HOURS)

        # Сравнение временных меток также выявляет
        # несовместимость timezone-aware и timezone-naive дат.
        _ = operator_time.iloc[0] - unitek_time.iloc[0]

    except (TypeError, ValueError) as exc:
        raise ValueError(
            "Временные метки АРМИТС и UNITEK имеют "
            "несовместимые форматы или часовые пояса. "
            "Необходимо проверить их до сопоставления."
        ) from exc

    # Полное сочетание событий двух источников.
    # Это позволяет найти несколько остановок UNITEK
    # для одной записи АРМИТС.
    operator_part = events.assign(_join_key=1)
    unitek_part = stops.assign(_join_key=1)

    pairs = operator_part.merge(
        unitek_part,
        on="_join_key",
        how="left",
        suffixes=("_operator", "_unitek"),
    )

    pairs = pairs.drop(columns=["_join_key"])

    # Разница: время остановки UNITEK минус время АРМИТС.
    pairs["time_difference_hours"] = (
        pairs["stop_start"] - pairs[OP_COL_STOP]
    ).dt.total_seconds() / 3600

    # Оставляем все пары в заданном окне.
    matched = pairs[
        pairs["time_difference_hours"].abs()
        <= MATCH_WINDOW_HOURS
    ].copy()

    # Отдельно сохраняем записи АРМИТС без найденных остановок.
    matched_operator_ids = set(matched["operator_row_id"].dropna())

    unmatched = events[
        ~events["operator_row_id"].isin(matched_operator_ids)
    ].copy()

    if not unmatched.empty:
        for column in stops.columns:
            if column not in unmatched.columns:
                unmatched[column] = pd.NA

        unmatched["time_difference_hours"] = pd.NA
        unmatched["match_status"] = "no_match"

    if not matched.empty:
        matched["match_status"] = "matched"

    result = pd.concat(
        [matched, unmatched],
        ignore_index=True,
        sort=False,
    )

    result = result.sort_values(
        ["operator_row_id", "stop_start"],
        na_position="last",
    ).reset_index(drop=True)

    logger.info(
        "Сопоставление завершено. Записей АРМИТС: %s; "
        "найдено пар: %s; записей без совпадений: %s.",
        len(events),
        len(matched),
        len(unmatched),
    )

    return result
