"""Structured logging setup for Pune FloodLens AI."""

import logging
import sys


def configure_logging(level: str = "INFO") -> None:
    """Configure application-wide structured console logging."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        stream=sys.stdout,
        force=True,
    )
