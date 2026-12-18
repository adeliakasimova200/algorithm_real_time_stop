"""Запуск обработки всех скважин."""

"""
Главный модуль проекта обнаружения остановок УЭЦН.
"""

import logging
from pathlib import Path

from config import (
    BASE_DIR,
    MANUFACTURER,
    DETECTED_STOPS_DIR,
    LOGS_DIR,
)

from data_loader import (
    load_telemetry,
    load_operator_data,
    save_results,
)

from signal_quality import analyze_signal_quality
from preprocessor import preprocess_telemetry
from detector import detect_stops
from utils import setup_logger, ensure_dir


# ============================================================
# НАСТРОЙКИ ЗАПУСКА
# ============================================================

# Пока проверяем одну скважину
TEST_WELL_ID = '617'


# ============================================================
# ОБРАБОТКА ОДНОЙ СКВАЖИНЫ
# ============================================================

def process_well(well_id: str) -> dict:

    logger = setup_logger(well_id, 'main')

    logger.info('=' * 60)
    logger.info(f'НАЧАЛО ОБРАБОТКИ СКВАЖИНЫ {well_id}')
    logger.info('=' * 60)

    result = {
        'well_id': well_id,
        'status': 'started',
        'telemetry_rows': 0,
        'quality_signals': 0,
        'detected_stops': 0,
        'error': None,
    }

    try:
        # 1. Загрузка телеметрии
        logger.info('Этап 1. Загрузка телеметрии')

        telemetry = load_telemetry(well_id)

        if telemetry.empty:
            logger.warning('Телеметрия отсутствует')
            result['status'] = 'no_telemetry'
            return result

        result['telemetry_rows'] = len(telemetry)

        # 2. Загрузка данных оператора
        logger.info('Этап 2. Загрузка данных АРМИТС')

        operator_data = load_operator_data(well_id)

        logger.info(
            f'Загружено операторских записей: {len(operator_data)}'
        )

        # 3. Анализ качества сигналов
        logger.info('Этап 3. Анализ качества телеметрии')

        quality_report = analyze_signal_quality(
            telemetry,
            well_id
        )

        result['quality_signals'] = len(quality_report)

        quality_dir = ensure_dir(
            Path('results') / 'signal_quality'
        )

        save_results(
            quality_report,
            well_id,
            quality_dir,
            'quality'
        )

        # 4. Предварительная обработка
        logger.info('Этап 4. Предварительная обработка')

        prepared = preprocess_telemetry(
            telemetry,
            well_id
        )

        if prepared.empty:
            logger.warning('После обработки данные отсутствуют')
            result['status'] = 'preprocessing_failed'
            return result

        # 5. Обнаружение кандидатов
        logger.info('Этап 5. Обнаружение остановок')

        stops = detect_stops(
            prepared,
            well_id
        )

        result['detected_stops'] = len(stops)

        # 6. Сохранение кандидатов
        logger.info('Этап 6. Сохранение результатов')

        ensure_dir(DETECTED_STOPS_DIR)

        if not stops.empty:
            save_results(
                stops,
                well_id,
                DETECTED_STOPS_DIR,
                'stops'
            )

        result['status'] = 'success'

        logger.info(
            f'Обработка завершена. '
            f'Найдено кандидатов: {len(stops)}'
        )

    except Exception as e:
        logger.exception(f'Ошибка обработки скважины: {e}')
        result['status'] = 'error'
        result['error'] = str(e)

    return result


# ============================================================
# ТОЧКА ВХОДА
# ============================================================

def main():

    ensure_dir(LOGS_DIR)
    ensure_dir(DETECTED_STOPS_DIR)

    logger = logging.getLogger('main_entry')
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter('%(asctime)s [%(levelname)s] %(message)s')
        )
        logger.addHandler(handler)

    logger.info('Запуск алгоритма обнаружения остановок УЭЦН')

    result = process_well(TEST_WELL_ID)

    logger.info('=' * 60)
    logger.info(f'Результат обработки: {result}')
    logger.info('=' * 60)


if __name__ == '__main__':
    main()
