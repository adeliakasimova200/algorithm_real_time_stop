import pandas as pd

from config import MATCH_WINDOW_HOURS, FREQ_COL


def _count_attempts(df_wide, window_start, window_end, freq_90):
    """Сколько раз частота поднималась выше 90% внутри окна."""
    mask = (df_wide.index >= window_start) & (df_wide.index <= window_end)
    if not mask.any():
        return 0
    sub = df_wide.loc[mask, FREQ_COL]
    above = sub > freq_90
    if above.empty:
        return 0
    transitions = int(((above) & (~above.shift(1, fill_value=False))).sum())
    return transitions


def _recovered_normal(df_wide, stop_end, freq_90):
    """Было ли восстановление нормальной работы после остановки."""
    after = df_wide[df_wide.index > stop_end]
    if after.empty:
        return False
    return bool(after[FREQ_COL].iloc[:50].max() >= freq_90)


def match_events(df_ops, col_stop, col_start, col_type,
                 stops, df_wide, thresholds):
    """Сопоставление записей оператора с найденными остановками.

    Для каждой записи оператора:
      - берём окно ±MATCH_WINDOW_HOURS,
      - находим все остановки в окне,
      - если одна — сопоставляем,
      - если несколько или ни одной — помечаем как неоднозначную.
    """
    window = pd.Timedelta(hours=MATCH_WINDOW_HOURS)
    stops = sorted(stops, key=lambda x: x[0])
    freq_90 = thresholds['freq_90']

    rows = []

    for idx, op in df_ops.iterrows():
        op_start = op[col_stop]
        op_end = op[col_start]
        op_type = op[col_type] if col_type in op else 'unknown'

        w_start = op_start - window
        w_end = op_start + window

        in_window = [
            (s, e) for s, e in stops
            if (s <= w_end and e >= w_start)
        ]

        if len(in_window) == 0:
            rows.append({
                'op_id': int(op['__id__']),
                'op_type': op_type,
                'operator_start': op_start,
                'operator_end': op_end,
                'real_start': pd.NaT,
                'real_end': pd.NaT,
                'diff_hours': None,
                'duration_min': None,
                'attempts': None,
                'recovered_normal': None,
                'ambiguous': True,
                'reason': 'no_stops_in_window',
                'window_start': w_start,
                'window_end': w_end,
            })
            continue

        if len(in_window) == 1:
            s, e = in_window[0]
            diff_h = (s - op_start).total_seconds() / 3600
            dur_min = (e - s).total_seconds() / 60
            attempts = _count_attempts(df_wide, s, e, freq_90)
            rec_norm = _recovered_normal(df_wide, e, freq_90)

            rows.append({
                'op_id': int(op['__id__']),
                'op_type': op_type,
                'operator_start': op_start,
                'operator_end': op_end,
                'real_start': s,
                'real_end': e,
                'diff_hours': diff_h,
                'duration_min': dur_min,
                'attempts': attempts,
                'recovered_normal': rec_norm,
                'ambiguous': False,
                'reason': 'matched',
                'window_start': w_start,
                'window_end': w_end,
            })
        else:
            # Несколько остановок в окне — неоднозначно
            rows.append({
                'op_id': int(op['__id__']),
                'op_type': op_type,
                'operator_start': op_start,
                'operator_end': op_end,
                'real_start': pd.NaT,
                'real_end': pd.NaT,
                'diff_hours': None,
                'duration_min': None,
                'attempts': None,
                'recovered_normal': None,
                'ambiguous': True,
                'reason': f'multiple_stops_in_window ({len(in_window)})',
                'window_start': w_start,
                'window_end': w_end,
            })

    return pd.DataFrame(rows)
