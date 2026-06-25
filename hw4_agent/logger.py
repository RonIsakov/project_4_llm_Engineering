"""Package logger: silent by default, configured by the bootstrap if wanted."""
from __future__ import annotations

import logging


def get_logger() -> logging.Logger:
    """Returns the package logger, attaching a NullHandler once."""
    logger = logging.getLogger("hw4_agent")
    if not logger.handlers:
        logger.addHandler(logging.NullHandler())
    return logger
