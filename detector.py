import numpy as np
import pandas as pd

from config import (
    FREQ_COL, LOAD_COL, CURRENT_COL, CURRENT_FALLBACK_COL,
    FREQ_ZERO, LOAD_ZERO,
    EXPAND_FRACTION, MERGE_SHORT_FRACTION, MERGE_LONG_FRACTION,
    MIN_STOP_DURATION_MIN, MAX_STOP_DURATION_MIN,
    GAP_THRESHOLD_FRACTION, GAP_THRESHOLD_MIN, GAP_THRESHOLD_MAX,
    CURRENT_DROP_FRACTION,
)


def _resolve_current_col(df_wide):
    if CURRENT_COL in df_wide.columns:
        return CURRENT_COL
    if CURRENT_FALLBACK_COL in df_wide.columns:
        return CURRENT_FALLBACK_COL
    return None


def compute_thresholds(df_wide):
    """Средние по рабочим режимам и пороги 90%."""
    working_mask = df_wide[FREQ_COL] > 40
    avg_freq = df_wide.loc[working_mask, FREQ_COL].mean()
    avg_load = df_wide.loc[working_mask, LOAD_COL].mean()

    current_col = _resolve_current_col(df_wide)
    avg_current = None
    current_threshold = None
    if current_col is not None:
        avg_current = df_wide.loc[working_mask, current_col].mean()
        current_threshold = avg_current * CURRENT_DROP_FRACTION

    return {
        'avg_freq': avg_freq,
        'avg_load': avg_load,
        'freq_90': avg_freq * EXPAND_FRACTION,
        'load_90': avg_load * EXPAND_FRACTION,
        'current_col': current_col,
        'avg_current': avg_current,
        'current_threshold': current_threshold,
    }


def find_anchors(df_wide):
    """Моменты, где оба параметра ниже порога нуля."""
    freq_zero = df_wide[FREQ_COL] < FREQ_ZERO
    load_zero = df_wide[LOAD_COL] < LOAD_ZERO
    is_anchor = freq_zero & load_zero

    anchors = []
    start = None
    for time, flag in is_anchor.items():
        if flag and start is None:
            start = time
        elif not flag and start is not None:
            anchors.append((start, time))
            start = None
    if start is not None:
        anchors.append((start, df_wide.index[-1]))
    return anchors


def expand_to_90(df_wide, anchors, freq_90, load_90):
    """Расширение якорей до 90% среднего."""
    expanded = []
    for a_start, a_end in anchors:
        s_idx = df_wide.index.get_loc(a_start)
        while s_idx > 0:
            if (df_wide[FREQ_COL].iloc[s_idx] >= freq_90 or
                    df_wide[LOAD_COL].iloc[s_idx] >= load_90):
                break
            s_idx -= 1

        e_idx = df_wide.index.get_loc(a_end)
        while e_idx < len(df_wide) - 1:
            if (df_wide[FREQ_COL].iloc[e_idx] >= freq_90 or
                    df_wide[LOAD_COL].iloc[e_idx] >= load_90):
                break
            e_idx += 1

        expanded.append((df_wide.index[s_idx], df_wide.index[e_idx]))
    return expanded


def compute_median_thresholds(expanded_dips):
    run_times = []
    for i in range(len(expanded_dips) - 1):
        run = (expanded_dips[i + 1][0] - expanded_dips[i][1]).total_seconds() / 60
        if run > 0:
            run_times.append(run)

    if run_times:
        median = float(np.median(run_times))
        return {
            'median_run': median,
            'merge_short': max(1.0, median * MERGE_SHORT_FRACTION),
            'merge_long': max(5.0, median * MERGE_LONG_FRACTION),
        }
    return {'median_run': 60.0, 'merge_short': 5.0, 'merge_long': 30.0}


def refine_end(df_wide, expanded_dips, merge_long):
    stable_time = pd.Timedelta(minutes=merge_long)
    refined = []
    for start, end in expanded_dips:
        current_end = end
        while True:
            next_dip = None
            for s, e in expanded_dips:
                if s > current_end:
                    next_dip = (s, e)
                    break
            if next_dip is None:
                break
            if (next_dip[0] - current_end) < stable_time:
                current_end = next_dip[1]
            else:
                break
        refined.append((start, current_end))
    return refined


def merge_intervals(intervals, gap_minutes):
    if not intervals:
        return []
    gap = pd.Timedelta(minutes=gap_minutes)
    result = []
    cur_s, cur_e = intervals[0]
    for nxt_s, nxt_e in intervals[1:]:
        if nxt_s - cur_e < gap:
            cur_e = max(cur_e, nxt_e)
        else:
            result.append((cur_s, cur_e))
            cur_s, cur_e = nxt_s, nxt_e
    result.append((cur_s, cur_e))
    return result


def filter_noise(intervals):
    if not intervals:
        return [], 5.0

    durations = np.array([(e - s).total_seconds() / 60 for s, e in intervals])
    sorted_durs = np.sort(durations)

    bins = np.logspace(
        np.log10(max(0.1, sorted_durs[0])),
        np.log10(sorted_durs[-1]),
        num=20
    )
    hist, bin_edges = np.histogram(sorted_durs, bins=bins)
    max_idx = int(np.argmax(hist))

    threshold = (
        bin_edges[max_idx + 1] * 1.5
        if max_idx < len(bin_edges) - 1
        else 5.0
    )
    threshold = max(MIN_STOP_DURATION_MIN, min(threshold, MAX_STOP_DURATION_MIN))

    min_duration = pd.Timedelta(minutes=threshold)
    filtered = [(s, e) for s, e in intervals if (e - s) >= min_duration]
    return filtered, threshold


def _current_confirms_stop(df_wide, idx, thresholds):
    """Проверка: ток упал ниже порога (или данных нет)."""
    current_col = thresholds['current_col']
    if current_col is None:
        return True  # нет тока — не можем проверить, считаем подтверждённым

    thresh = thresholds['current_threshold']
    if thresh is None:
        return True

    val = df_wide[current_col].iloc[idx]
    if pd.isna(val):
        return True
    return val < thresh


def recover_lost_anchors(df_wide, anchors, merged_dips, thresholds):
    """Проверка потерянных якорей по пропускам + подтверждение током."""
    final_set = set(merged_dips)
    lost = [a for a in anchors if a not in final_set]

    if merged_dips:
        stop_durations = [(e - s).total_seconds() / 60 for s, e in merged_dips]
        median_stop = float(np.median(stop_durations))
        gap_threshold = pd.Timedelta(
            minutes=max(GAP_THRESHOLD_MIN,
                        min(median_stop * GAP_THRESHOLD_FRACTION, GAP_THRESHOLD_MAX))
        )
    else:
        gap_threshold = pd.Timedelta(minutes=15)

    recovered = []
    ambiguous = []

    for a_start, a_end in lost:
        idx = df_wide.index.get_loc(a_start)
        left_gap = df_wide.index[idx] - df_wide.index[idx - 1] if idx > 0 else pd.Timedelta(0)

        idx_end = df_wide.index.get_loc(a_end)
        right_gap = (
            df_wide.index[idx_end + 1] - df_wide.index[idx_end]
            if idx_end < len(df_wide) - 1 else pd.Timedelta(0)
        )

        has_long_gap = (left_gap > gap_threshold) or (right_gap > gap_threshold)
        if not has_long_gap:
            continue

        # Ищем >90% в обе стороны
        s_idx = df_wide.index.get_loc(a_start)
        while s_idx > 0:
            if (df_wide[FREQ_COL].iloc[s_idx] >= thresholds['freq_90'] or
                    df_wide[LOAD_COL].iloc[s_idx] >= thresholds['load_90']):
                break
            s_idx -= 1

        e_idx = df_wide.index.get_loc(a_end)
        while e_idx < len(df_wide) - 1:
            if (df_wide[FREQ_COL].iloc[e_idx] >= thresholds['freq_90'] or
                    df_wide[LOAD_COL].iloc[e_idx] >= thresholds['load_90']):
                break
            e_idx += 1

        rec_start = df_wide.index[s_idx]
        rec_end = df_wide.index[e_idx]

        # Проверка током в момент якоря
        anchor_mid_idx = (s_idx + e_idx) // 2
        if _current_confirms_stop(df_wide, anchor_mid_idx, thresholds):
            recovered.append((rec_start, rec_end))
        else:
            ambiguous.append({
                'anchor_start': a_start,
                'anchor_end': a_end,
                'recovered_start': rec_start,
                'recovered_end': rec_end,
                'reason': 'current_not_confirmed',
            })

    return recovered, ambiguous


def detect_stops(df_wide):
    """Полный пайплайн детекции остановок."""
    thresholds = compute_thresholds(df_wide)
    anchors = find_anchors(df_wide)
    expanded = expand_to_90(
        df_wide, anchors, thresholds['freq_90'], thresholds['load_90']
    )

    med = compute_median_thresholds(expanded)
    refined = refine_end(df_wide, expanded, med['merge_long'])

    merged_short = merge_intervals(refined, med['merge_short'])
    filtered, min_dur = filter_noise(merged_short)
    merged_long = merge_intervals(filtered, med['merge_long'])

    recovered, ambiguous = recover_lost_anchors(
        df_wide, anchors, merged_long, thresholds
    )

    all_stops = sorted(merged_long + recovered, key=lambda x: x[0])
    all_stops = merge_intervals(all_stops, med['merge_short'])
    all_stops = merge_intervals(all_stops, med['merge_long'])

    return {
        'stops': all_stops,
        'thresholds': thresholds,
        'median': med,
        'min_stop_duration': min_dur,
        'anchors': anchors,
        'recovered': recovered,
        'ambiguous': ambiguous,
    }
