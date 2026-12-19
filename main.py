
import logging
from pathlib import Path

from config import (
    RESULTS_DIR,
    DETECTED_STOPS_DIR,
    LOGS_DIR,
    SIGNAL_QUALITY_DIR,
    MATCHED_EVENTS_DIR,
)

from data_loader import (
    load_telemetry,
    load_operator_data,
    save_results,
)
from preprocessor import preprocess_telemetry
from signal_quality import analyze_signal_quality
from detector import detect_stops
from stop_extractor import extract_events
from recovery import analyze_recovery
from matcher import match_events
from visualizer import plot_signals
from utils import setup_logger, ensure_dir


TEST_WELL_ID = "1004"


def save_stage(data, well_id, folder, prefix, logger):
    if data is None or data.empty:
        logger.info("%s: данных нет.", prefix)
        return

    folder = ensure_dir(folder)
    save_results(data, well_id, folder, prefix)
    logger.info("%s: сохранено строк — %d", prefix, len(data))


def process_well(well_id):
    logger = setup_logger(well_id, "main")

    result = {
        "well_id": str(well_id),
        "status": "started",
        "telemetry_rows": 0,
        "quality_signals": 0,
        "timeline_rows": 0,
        "candidate_events": 0,
        "recovery_events": 0,
        "operator_records": 0,
        "matched_records": 0,
        "error": None,
    }

    try:
        telemetry = load_telemetry(well_id)

        if telemetry.empty:
            result["status"] = "no_telemetry"
            return result

        result["telemetry_rows"] = len(telemetry)

        operator_data = load_operator_data(well_id)
        result["operator_records"] = len(operator_data)

        quality = analyze_signal_quality(telemetry, well_id)
        result["quality_signals"] = len(quality)

        save_stage(
            quality,
            well_id,
            SIGNAL_QUALITY_DIR,
            "quality",
            logger,
        )

        prepared = preprocess_telemetry(telemetry, well_id)

        if prepared.empty:
            result["status"] = "preprocessing_failed"
            return result

        timeline = detect_stops(prepared, well_id)
        result["timeline_rows"] = len(timeline)

        save_stage(
            timeline,
            well_id,
            RESULTS_DIR / "detection_timeline",
            "timeline",
            logger,
        )

        events = extract_events(timeline, well_id)
        result["candidate_events"] = len(events)

        save_stage(
            events,
            well_id,
            DETECTED_STOPS_DIR,
            "stops",
            logger,
        )

        recovery_events = analyze_recovery(events, well_id)
        result["recovery_events"] = len(recovery_events)

        save_stage(
            recovery_events,
            well_id,
            RESULTS_DIR / "recovery",
            "recovery",
            logger,
        )

        matched = match_events(
            recovery_events,
            operator_data,
            well_id,
        )

        result["matched_records"] = len(matched)

        save_stage(
            matched,
            well_id,
            MATCHED_EVENTS_DIR,
            "matched",
            logger,
        )

        plot_path = RESULTS_DIR / "plots" / f"{well_id}_signals.html"

        plot_signals(
            timeline,
            well_id,
            operator_events=operator_data,
            stop_events=recovery_events,
            output_path=plot_path,
        )

        result["status"] = "success"

    except Exception as error:
        logger.exception("Ошибка обработки скважины %s", well_id)
        result["status"] = "error"
        result["error"] = str(error)

    return result


def main():
    ensure_dir(LOGS_DIR)
    ensure_dir(RESULTS_DIR)
    ensure_dir(DETECTED_STOPS_DIR)

    result = process_well(TEST_WELL_ID)
    print(result)


if __name__ == "__main__":
    main()
