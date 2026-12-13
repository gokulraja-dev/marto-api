"""Structured (JSON-lines) application logging.

Rules: log events and identifiers, never secrets. Do not pass passwords, tokens, cookies,
Authorization headers or request bodies to these loggers.
"""

import json
import logging
import sys
from datetime import UTC, datetime

from app.core.config import settings

LOGGER_NAME = "marto"

_RESERVED = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in _RESERVED and not key.startswith("_"):
                entry[key] = value
        if record.exc_info and record.exc_info[0] is not None:
            # Exception *type* only: messages can embed SQL parameters or user input.
            entry["error_type"] = record.exc_info[0].__name__
        return json.dumps(entry, default=str)


def setup_logging() -> logging.Logger:
    """Configure the 'marto' logger once; safe to call repeatedly (no duplicate handlers)."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(settings.LOG_LEVEL.upper())
    logger.propagate = False
    if not any(getattr(h, "_marto", False) for h in logger.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        handler._marto = True  # type: ignore[attr-defined]
        logger.addHandler(handler)
    return logger


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"{LOGGER_NAME}.{name}")
