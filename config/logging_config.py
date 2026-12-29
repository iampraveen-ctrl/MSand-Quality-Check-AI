"""Logging configuration for MSand Quality Check AI.

Writes structured logs to both stdout and a rotating log file inside logs/.
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler

from config.settings import LOGS_DIR, ensure_runtime_directories

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
LOG_FILE_NAME = "msand_app.log"


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Initialize root application logging once and return the app logger."""
    ensure_runtime_directories()

    root_logger = logging.getLogger("msand")
    if root_logger.handlers:
        return root_logger

    root_logger.setLevel(level)
    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    log_path = LOGS_DIR / LOG_FILE_NAME
    try:
        file_handler = RotatingFileHandler(
            filename=log_path,
            maxBytes=2 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    except OSError as exc:
        root_logger.warning("Could not create log file at %s: %s", log_path, exc)

    root_logger.propagate = False
    return root_logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the 'msand' namespace."""
    configure_logging()
    clean_name = name.removeprefix("msand.")
    return logging.getLogger(f"msand.{clean_name}")
