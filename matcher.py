
from __future__ import annotations

import logging

import pandas as pd

from config import MATCH_WINDOW_HOURS, OP_COL_STOP
from utils import setup_logger


def _prepare_unitek_stops(df: pd.DataFrame) -> pd.DataFrame:
    """Подготавливает события UNITEK, сохраняя исходные столбцы."""

    if df is None or df.empty:
        return pd.DataFrame()

    if "stop_start" not in df.columns:
        raise ValueError(
            "В таблице UNITEK отсутствует stop_start."
        )

    result = df.copy()

    result["stop_start"] = pd.to_datetime(
        result["stop_start"],
        errors="coerce",
        utc=True,
    )

    invalid = result["stop_start"].isna()

    if invalid.any():
        logging.warning(
            "UNITEK: исключено некорректных дат: %d",
            int(invalid.sum()),
        )

    result = result.loc[~invalid].copy()

    if "unitek_row_id" not in result.columns:
        result["unitek_row_id"] = range(len(result))

    return result.sort_values("stop_start").reset_index(drop=True)


def _prepare_operator_events(df: pd.DataFrame) -> pd.DataFrame:
    """
    Подготавливает АРМИТС.

    Исходные даты остаются строками.
    Часовой пояс не предполагается и не преобразуется.
    """

    if df is None or df.empty:
        return pd.DataFrame()

    if OP_COL_STOP not in df.columns:
        raise ValueError(
            f"В АРМИТС отсутствует столбец {OP_COL_STOP!r}. "
            f"Доступные столбцы: {list(df.columns)}"
        )

    result = df.copy()

    if "operator_row_id" not in result.columns:
        result["operator_row_id"] = range(len(result))

    # Сохраняем исходное значение даты без преобразования.
    result["operator_stop_time_raw"] = (
        result[OP_COL_STOP].astype("string")
    )

    return result.reset_index(drop=True)


def _empty_match_columns(result: pd.DataFrame) -> pd.DataFrame:
    result["unitek_row_id"] = pd.NA
    result["unitek_stop_start"] = pd.NaT
    result["time_difference_hours"] = pd.NA
    result["match_status"] = "no_match"
    return result


def match_events(
    unitek_stops: pd.DataFrame,
    operator_events: pd.DataFrame,
    well_id: str | int = "unknown",
    timezone_verified: bool = False,
) -> pd.DataFrame:
    """
    Сопоставляет события UNITEK и АРМИТС.

    Для каждой записи АРМИТС ищутся все события UNITEK
    в окне ± MATCH_WINDOW_HOURS.

    По умолчанию сопоставление заблокировано до подтверждения
    часового пояса АРМИТС.

    Важно: timezone_verified=True разрешается передавать
    только после документального подтверждения временной зоны.
    """

    logger = setup_logger(well_id, name="matcher")

    stops = _prepare_unitek_stops(unitek_stops)
    events = _prepare_operator_events(operator_events)

    if events.empty:
        logger.warning("Нет записей АРМИТС.")
        return pd.DataFrame()

    if not timezone_verified:
        result = _empty_match_columns(events)
        result["match_status"] = "timezone_unverified"

        logger.warning(
            "Сопоставление не выполнено: часовой пояс АРМИТС "
            "не подтверждён. Записей: %d",
            len(events),
        )

        return result

    # После подтверждения часового пояса даты АРМИТС
    # интерпретируются как UTC только при явном подтверждении,
    # что исходные значения действительно заданы в UTC.
    operator_times = pd.to_datetime(
        events[OP_COL_STOP],
        errors="coerce",
        utc=True,
    )

    invalid = operator_times.isna()

    events = events.loc[~invalid].copy()
    events["_operator_time_utc"] = operator_times.loc[
        ~invalid
    ].values

    if events.empty:
        logger.warning("Нет корректных дат АРМИТС.")
        return _empty_match_columns(events)

    if stops.empty:
        result = _empty_match_columns(events)
        result["match_status"] = "no_unitek_stops"
        return result

    window = pd.Timedelta(hours=MATCH_WINDOW_HOURS)

    # Сортировка для поиска диапазонов без декартова соединения.
    stops = stops.sort_values("stop_start").reset_index(drop=True)

    stop_times = stops["stop_start"]

    records = []

    for _, operator_row in events.iterrows():
        operator_time = operator_row["_operator_time_utc"]

        left = operator_time - window
        right = operator_time + window

        start_idx = stop_times.searchsorted(left, side="left")
        end_idx = stop_times.searchsorted(right, side="right")

        candidates = stops.iloc[start_idx:end_idx]

        if candidates.empty:
            record = operator_row.to_dict()
            record.update({
                "unitek_row_id": pd.NA,
                "unitek_stop_start": pd.NaT,
                "time_difference_hours": pd.NA,
                "match_status": "no_match",
            })
            records.append(record)
            continue

        for _, stop_row in candidates.iterrows():
            record = operator_row.to_dict()
            record.update(stop_row.to_dict())

            difference = (
                stop_row["stop_start"] - operator_time
            ).total_seconds() / 3600

            record["unitek_stop_start"] = stop_row["stop_start"]
            record["time_difference_hours"] = difference
            record["match_status"] = "matched"

            records.append(record)

    result = pd.DataFrame(records)

    result = result.drop(
        columns=["_operator_time_utc"],
        errors="ignore",
    )

    result = result.sort_values(
        ["operator_row_id", "unitek_stop_start"],
        na_position="last",
    ).reset_index(drop=True)

    matched_count = int(
        result["match_status"].eq("matched").sum()
    )

    unmatched_count = int(
        result["match_status"].eq("no_match").sum()
    )

    logger.info(
        "Сопоставление завершено. АРМИТС: %d; "
        "совпадений: %d; без совпадений: %d.",
        len(events),
        matched_count,
        unmatched_count,
    )

    return result


def match_stops_with_operator(
    unitek_stops: pd.DataFrame,
    operator_events: pd.DataFrame,
    well_id: str | int = "unknown",
    timezone_verified: bool = False,
) -> pd.DataFrame:
    """Совместимость с альтернативным названием функции."""

    return match_events(
        unitek_stops,
        operator_events,
        well_id,
        timezone_verified,
    )
