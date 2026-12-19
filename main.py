import pandas as pd

from config import BASE_DATA_DIR, TELEMETRY_MANUFACTURER
from data_loader import load_telemetry, load_operator
from detector import detect_stops
from matcher import match_events
from utils import has_time_overlaps
from visualizer import plot_well


def process_well(well_id, do_plot=False,
                 telemetry_manufacturer=TELEMETRY_MANUFACTURER):
    print(f"\n===== Скважина {well_id} =====")

    df_wide = load_telemetry(well_id, telemetry_manufacturer)
    df_ops, col_stop, col_start, col_type = load_operator(well_id)

    overlaps = has_time_overlaps(df_ops, col_stop, col_start)
    if overlaps:
        print(f"Наложения у оператора: {len(overlaps)}")

    det = detect_stops(df_wide)
    stops = det['stops']
    thresholds = det['thresholds']

    print(f"Найдено остановок: {len(stops)}")
    print(f"Восстановлено якорей: {len(det['recovered'])}")
    print(f"Неоднозначных (не подтверждены током): {len(det['ambiguous'])}")
    print(f"Порог шума: {det['min_stop_duration']:.1f} мин")
    print(f"Медиана работы: {det['median']['median_run']:.1f} мин")
    print(f"merge_short: {det['median']['merge_short']:.1f} мин")
    print(f"merge_long: {det['median']['merge_long']:.1f} мин")

    df_match = match_events(
        df_ops, col_stop, col_start, col_type,
        stops, df_wide, thresholds
    )

    matched = (~df_match['ambiguous']).sum()
    print(f"Сопоставлено (однозначно): {matched} из {len(df_ops)}")
    print(f"Неоднозначных: {df_match['ambiguous'].sum()}")

    if do_plot:
        plot_well(
            df_wide, df_ops, df_match, thresholds, stops,
            col_stop, col_start, well_id
        )

    return {
        'well_id': well_id,
        'stops_count': len(stops),
        'recovered': len(det['recovered']),
        'ambiguous_detection': len(det['ambiguous']),
        'matched': matched,
        'ambiguous_match': int(df_match['ambiguous'].sum()),
        'operator_records': len(df_ops),
        'df_match': df_match,
        'stops': stops,
        'detection': det,
    }


def run_all(do_plot_for=None):
    do_plot_for = do_plot_for or []
    tel_dir = BASE_DATA_DIR / TELEMETRY_MANUFACTURER
    well_ids = sorted([p.name for p in tel_dir.iterdir() if p.is_dir()])

    summary = []
    for well_id in well_ids:
        try:
            res = process_well(well_id, do_plot=(well_id in do_plot_for))
            summary.append(res)
        except Exception as e:
            print(f"[!] Ошибка по скважине {well_id}: {e}")

    print("\n===== СВОДКА =====")
    for res in summary:
        print(
            f"Скважина {res['well_id']}: "
            f"остановок={res['stops_count']}, "
            f"восстановлено={res['recovered']}, "
            f"сопоставлено={res['matched']}/{res['operator_records']}, "
            f"неоднозначно={res['ambiguous_match']}"
        )

    return summary


if __name__ == '__main__':
    run_all(do_plot_for=['617'])
