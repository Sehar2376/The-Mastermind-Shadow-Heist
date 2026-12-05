"""Logging setup. Logging can be switched on or off from settings.py or the CLI.

All project loggers live under the name "mastermind" so one switch controls
them all. Errors are always shown, even when normal logging is turned off.
"""

from __future__ import annotations

import logging
import sys
from typing import Final

import settings

ROOT_LOGGER_NAME: Final[str] = "mastermind"


def get_logger(name: str) -> logging.Logger:
    """Return a child logger such as "mastermind.state"."""
    return logging.getLogger(f"{ROOT_LOGGER_NAME}.{name}")


def _parse_level(level_name: str) -> int:
    """Convert "INFO" to logging.INFO. Unknown names fall back to INFO."""
    level = getattr(logging, level_name.upper(), None)
    return level if isinstance(level, int) else logging.INFO


def configure_logging(
    enabled: bool = settings.LOG_ENABLED,
    level: str = settings.LOG_LEVEL,
    log_file: str | None = settings.LOG_FILE,
) -> None:
    """Set up console (and optional file) logging.

    Args:
        enabled: False shows only errors.
        level: Minimum level name when enabled, such as "DEBUG" or "INFO".
        log_file: Optional path. If it cannot be opened we warn and carry on.
    """
    root = logging.getLogger(ROOT_LOGGER_NAME)
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()

    root.setLevel(_parse_level(level) if enabled else logging.ERROR)
    root.propagate = False
    formatter = logging.Formatter(settings.LOG_FORMAT)

    console = logging.StreamHandler(sys.stderr)
    console.setFormatter(formatter)
    root.addHandler(console)

    if log_file:
        try:
            file_handler = logging.FileHandler(log_file, encoding="utf-8")
        except OSError as exc:
            root.warning("Could not open log file %r: %s", log_file, exc)
        else:
            file_handler.setFormatter(formatter)
            root.addHandler(file_handler)
