"""
Centralized logging configuration for the Restaurant Deal Hunter Agent.
"""

import io
import logging
import sys
from typing import Optional


def get_logger(name: str, level: Optional[int] = None) -> logging.Logger:
    """
    Create and return a configured logger instance.

    Args:
        name: Logger name (typically __name__ of the calling module).
        level: Optional logging level override. Defaults to INFO.

    Returns:
        Configured Logger instance.
    """
    logger = logging.getLogger(name)

    if logger.handlers:
        return logger

    log_level = level if level is not None else logging.INFO
    logger.setLevel(log_level)

    # Wrap stdout in a UTF-8 writer so ₹ and other Unicode symbols
    # work even on Windows consoles that default to cp1252.
    stdout = sys.stdout
    needs_wrap = (
        hasattr(stdout, "buffer")
        and getattr(stdout, "encoding", "").lower().replace("-", "") not in ("utf8", "utf-8")
    )
    if needs_wrap:
        try:
            stdout = io.TextIOWrapper(
                stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True
            )
        except Exception:
            pass  # Fall back to sys.stdout as-is

    handler = logging.StreamHandler(stdout)
    handler.setLevel(log_level)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger
