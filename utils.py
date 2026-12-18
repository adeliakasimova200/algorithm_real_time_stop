
"""
Вспомогательные функции проекта:
логирование, создание директорий и форматирование времени.
"""

import logging
from datetime import datetime
from pathlib import Path

from config import LOGS_DIR


def setup_logger(well_id: str, name: str = "app") -> logging.Logger:
    """
    Создаёт отдельный логгер для каждой скважины и модуля.

    Например:
    617_data_loader
    617_detector
    618_data_loader
    """
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    logger_name = f"{well_id}_{name}"
    logger = logging.getLogger(logger_name)

    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    log_file = LOGS_DIR / f"{well_id}_{name}.log"

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(
        log_file,
        encoding="utf-8",
        mode="a",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


def ensure_dir(path: Path) -> Path:
    """Создаёт директорию, если она отсутствует."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def format_duration(td) -> str:
    """Преобразует длительность в читаемый формат."""
    total_seconds = int(td.total_seconds())

    days, remainder = divmod(total_seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)

    parts = []

    if days:
        parts.append(f"{days}д")

    if hours:
        parts.append(f"{hours}ч")

    if minutes:
        parts.append(f"{minutes}м")

    if seconds or not parts:
        parts.append(f"{seconds}с")

    return " ".join(parts)


def timestamp_now() -> str:
    """Возвращает текущее время в текстовом формате."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
