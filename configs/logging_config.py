"""Centralized logging configuration.

``setup_logging()`` is called once at each application entry point (API
startup, ETL job entry point, CLI scripts) — never inside library modules.
Library modules only ever call ``logging.getLogger(__name__)`` and log
through it; they never configure handlers themselves. This avoids the
classic bug where multiple ``logging.basicConfig()`` calls across modules
silently conflict, with behavior depending on import order.
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from configs.settings import Settings, get_settings

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

LOGS_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_FILE = LOGS_DIR / "retailiq.log"

MAX_BYTES = 5 * 1024 * 1024  # 5 MB per log file
BACKUP_COUNT = 5  # keep 5 rotated files before discarding the oldest


def setup_logging(settings: Settings | None = None) -> None:
    """Configure the root logger with console + rotating file handlers.

    Idempotent: calling this more than once (e.g. in tests) will not
    duplicate handlers.
    """
    settings = settings or get_settings()
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(settings.log_level)

    # Guard on our own sentinel rather than "any handlers exist" — test
    # runners (pytest's caplog) and other tooling may attach their own
    # handlers to the root logger independently of this function.
    if getattr(root_logger, "_retailiq_configured", False):
        return

    formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    file_handler = RotatingFileHandler(
        LOG_FILE, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    root_logger._retailiq_configured = True
