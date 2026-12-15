"""Persistent, size-capped plugin log."""

from __future__ import annotations

import logging
from collections import deque
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOGGER_NAME = "kdeconnect_deck"
LOG_FILE = "plugin.log"
_FORMAT = "%(asctime)s %(levelname)s %(message)s"


def setup_logging(log_dir: Path) -> logging.Logger:
    """Attach one RotatingFileHandler for log_dir/plugin.log. Safe to call repeatedly."""
    logger = logging.getLogger(LOGGER_NAME)
    path = Path(log_dir) / LOG_FILE
    target = str(path.resolve())
    for handler in list(logger.handlers):
        if getattr(handler, "_kdeconnect_deck", False):
            if handler.baseFilename == target:
                return logger
            logger.removeHandler(handler)
            handler.close()
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(path, maxBytes=1_000_000, backupCount=1, encoding="utf-8")
    handler.setFormatter(logging.Formatter(_FORMAT))
    handler._kdeconnect_deck = True
    logger.addHandler(handler)
    if logger.level == logging.NOTSET:
        logger.setLevel(logging.INFO)
    return logger


def tail(path: Path, lines: int = 200) -> list[str]:
    if lines <= 0:
        return []
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return [line.rstrip("\n") for line in deque(fh, maxlen=lines)]
    except OSError:
        return []
