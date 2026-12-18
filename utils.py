"""
Вспомогательные функции: логирование, работа с путями, утилиты.
"""

import logging
from pathlib import Path
from datetime import datetime

from config import LOGS_DIR


def setup_logger(well_id: str, name: str = 'app') -> logging.Logger:
    """
    Создаёт и настраивает логгер для конкретной скважины и этапа обработки.

    Args:
        well_id: ID скважины.
        name: Имя логгера.

    Returns:
        Настроенный объект logging.Logger.
    """
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / f'{well_id}_{name}.log'

    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    # Очищаем хендлеры, если логгер уже был создан
    logger.handlers.clear()

    # File handler
    fh = logging.FileHandler(log_file, encoding='utf-8', mode='a')
    fh.setLevel(logging.DEBUG)
    fmt = logging.Formatter('%(asctime)s [%(levelname)s] %(message)s',
                            datefmt='%Y-%m-%d %H:%M:%S')
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    # Console handler
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    return logger


def ensure_dir(path: Path) -> Path:
    """Гарантирует, что директория существует. Создаёт при необходимости."""
    path.mkdir(parents=True, exist_ok=True)
    return path


def format_duration(td) -> str:
    """Форматирует timedelta в читаемую строку (дни, часы, минуты, секунды)."""
    total_seconds = int(td.total_seconds())
    days, remainder = divmod(total_seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)

    parts = []
    if days:
        parts.append(f'{days}д')
    if hours:
        parts.append(f'{hours}ч')
    if minutes:
        parts.append(f'{minutes}м')
    if seconds or not parts:
        parts.append(f'{seconds}с')

    return ' '.join(parts)


def timestamp_now() -> str:
    """Возвращает текущую метку времени в формате строки."""
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')
