
"""Главный модуль алгоритма обнаружения остановок УЭЦН."""

import logging
from pathlib import Path

from config import (
    BASE_DIR,
    DETECTED_STOPS_DIR,
    LOGS_DIR,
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


# ============================================================
# НАСТРОЙКИ ЗАПУСКА
# ============================================================

# Пока тестируем на скважине 1004.
TEST_WELL_ID = "1004"

# Часовой пояс АРМИТС пока не подтверждён.
ARMITS_TIMEZONE_VERIFIED = False

RESULTS_DIR = Path("results")


# ============================================================
# СОХРАНЕНИЕ РЕЗУЛЬТАТОВ
# ============================================================

def save_stage(data, well_id, folder, prefix, logger):
    """Сохраняет результат этапа, если таблица не пустая."""

    if data is None or data.empty:
        logger.info(f"{prefix}: данных для сохранения нет.")
        return

    output_dir = ensure_dir(folder)

    save_results(
        data,
        well_id,
        output_dir,
        prefix,
    )

    logger.info(
        f"{prefix}: сохранено строк — {len(data)}."
    )


# ============================================================
# ОБРАБОТКА ОДНОЙ СКВАЖИНЫ
# ============================================================

def process_well(well_id: str) -> dict:

    logger = setup_logger(well_id, "main")

    logger.info("=" * 65)
    logger.info(f"НАЧАЛО ОБРАБОТКИ СКВАЖИНЫ {well_id}")
    logger.info("=" * 65)

    result = {
        "well_id": well_id,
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
        # ----------------------------------------------------
        # 1. ЗАГРУЗКА ТЕЛЕМЕТРИИ
        # ----------------------------------------------------

        logger.info("Этап 1/9. Загрузка телеметрии.")

        telemetry = load_telemetry(well_id)

        if telemetry.empty:
            logger.warning("Телеметрия отсутствует.")
            result["status"] = "no_telemetry"
            return result

        result["telemetry_rows"] = len(telemetry)

        logger.info(
            f"Загружено измерений: {len(telemetry):,}"
        )

        # ----------------------------------------------------
        # 2. ЗАГРУЗКА АРМИТС
        # ----------------------------------------------------

        logger.info("Этап 2/9. Загрузка данных АРМИТС.")

        operator_data = load_operator_data(well_id)

        result["operator_records"] = len(operator_data)

        logger.info(
            f"Загружено записей АРМИТС: {len(operator_data)}"
        )

        # ----------------------------------------------------
        # 3. АНАЛИЗ КАЧЕСТВА СИГНАЛОВ
        # ----------------------------------------------------

        logger.info("Этап 3/9. Анализ качества сигналов.")

        quality_report = analyze_signal_quality(
            telemetry,
            well_id,
        )

        result["quality_signals"] = len(quality_report)

        save_stage(
            quality_report,
            well_id,
            RESULTS_DIR / "signal_quality",
            "quality",
            logger,
        )

        # ----------------------------------------------------
        # 4. ПРЕДОБРАБОТКА
        # ----------------------------------------------------

        logger.info("Этап 4/9. Предварительная обработка.")

        prepared = preprocess_telemetry(
            telemetry,
            well_id,
        )

        if prepared.empty:
            logger.warning(
                "После предобработки данные отсутствуют."
            )
            result["status"] = "preprocessing_failed"
            return result

        logger.info(
            f"Подготовлено строк: {len(prepared):,}"
        )

        # ----------------------------------------------------
        # 5. ОБНАРУЖЕНИЕ КАНДИДАТОВ
        # ----------------------------------------------------

        logger.info("Этап 5/9. Анализ состояния оборудования.")

        timeline = detect_stops(
            prepared,
            well_id,
        )

        result["timeline_rows"] = len(timeline)

        logger.info(
            f"Получено временных точек: {len(timeline):,}"
        )

        save_stage(
            timeline,
            well_id,
            RESULTS_DIR / "detection_timeline",
            "timeline",
            logger,
        )

        # ----------------------------------------------------
        # 6. ИЗВЛЕЧЕНИЕ СОБЫТИЙ
        # ----------------------------------------------------

        logger.info("Этап 6/9. Извлечение событий остановки.")

        events = extract_events(
            timeline,
            well_id,
        )

        result["candidate_events"] = len(events)

        save_stage(
            events,
            well_id,
            DETECTED_STOPS_DIR,
            "stops",
            logger,
        )

        logger.info(
            f"Извлечено событий: {len(events)}"
        )

        # ----------------------------------------------------
        # 7. АНАЛИЗ ПОПЫТОК ВОССТАНОВЛЕНИЯ
        # ----------------------------------------------------

        logger.info("Этап 7/9. Анализ попыток восстановления.")

        recovery_events = analyze_recovery(
            events,
            well_id,
        )

        result["recovery_events"] = len(recovery_events)

        save_stage(
            recovery_events,
            well_id,
            RESULTS_DIR / "recovery",
            "recovery",
            logger,
        )

        # ----------------------------------------------------
        # 8. СОПОСТАВЛЕНИЕ С АРМИТС
        # ----------------------------------------------------

        logger.info("Этап 8/9. Сопоставление с АРМИТС.")

        matched = match_events(
            recovery_events,
            operator_data,
            well_id,
            timezone_verified=ARMITS_TIMEZONE_VERIFIED,
        )

        result["matched_records"] = len(matched)

        save_stage(
            matched,
            well_id,
            RESULTS_DIR / "matched_events",
            "matched",
            logger,
        )

        if not ARMITS_TIMEZONE_VERIFIED:
            logger.warning(
                "Сопоставление по времени не выполнено: "
                "часовой пояс АРМИТС не подтверждён."
            )

        # ----------------------------------------------------
        # 9. ВИЗУАЛИЗАЦИЯ
        # ----------------------------------------------------

        logger.info("Этап 9/9. Построение графиков.")

        plots_dir = ensure_dir(
            RESULTS_DIR / "plots"
        )

        plot_path = plots_dir / f"{well_id}_signals.html"

        plot_signals(
            timeline,
            well_id,
            operator_events=operator_data,
            stop_events=recovery_events,
            output_path=plot_path,
            timezone_verified=ARMITS_TIMEZONE_VERIFIED,
        )

        logger.info(
            f"График сохранён: {plot_path}"
        )

        result["status"] = "success"

        logger.info("=" * 65)
        logger.info(
            f"ОБРАБОТКА СКВАЖИНЫ {well_id} ЗАВЕРШЕНА"
        )
        logger.info(f"Событий: {result['candidate_events']}")
        logger.info("=" * 65)

    except Exception as error:
        logger.exception(
            f"Ошибка обработки скважины {well_id}: {error}"
        )

        result["status"] = "error"
        result["error"] = str(error)

    finally:
        # Освобождаем ссылки на большие таблицы.
        for name in (
            "telemetry",
            "prepared",
            "timeline",
            "quality_report",
            "operator_data",
            "events",
            "recovery_events",
            "matched",
        ):
            if name in locals():
                del locals()[name]

    return result


# ============================================================
# ТОЧКА ВХОДА
# ============================================================

def main():

    ensure_dir(LOGS_DIR)
    ensure_dir(DETECTED_STOPS_DIR)
    ensure_dir(RESULTS_DIR)

    logger = logging.getLogger("main_entry")
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s [%(levelname)s] %(message)s"
            )
        )
        logger.addHandler(handler)

    logger.info(
        "ЗАПУСК АЛГОРИТМА ОБНАРУЖЕНИЯ ОСТАНОВОК УЭЦН"
    )

    result = process_well(TEST_WELL_ID)

    logger.info("=" * 65)
    logger.info("ИТОГОВЫЙ РЕЗУЛЬТАТ")
    logger.info(result)
    logger.info("=" * 65)


if __name__ == "__main__":
    main()
