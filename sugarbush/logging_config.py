"""Custom logging configuration with verbosity levels."""

import logging
import sys
from typing import Optional

# Define custom logging level constants
VERBOSE = 18
DETAIL = 16
TRACE = 14
FINE = 12

# Register custom logging levels
logging.addLevelName(VERBOSE, "VERBOSE")
logging.addLevelName(DETAIL, "DETAIL")
logging.addLevelName(TRACE, "TRACE")
logging.addLevelName(FINE, "FINE")


def verbose(self, message: str, *args, **kwargs) -> None:
    """Log a message with severity 'VERBOSE'."""
    if self.isEnabledFor(VERBOSE):
        self._log(VERBOSE, message, args, **kwargs)


def detail(self, message: str, *args, **kwargs) -> None:
    """Log a message with severity 'DETAIL'."""
    if self.isEnabledFor(DETAIL):
        self._log(DETAIL, message, args, **kwargs)


def trace(self, message: str, *args, **kwargs) -> None:
    """Log a message with severity 'TRACE'."""
    if self.isEnabledFor(TRACE):
        self._log(TRACE, message, args, **kwargs)


def fine(self, message: str, *args, **kwargs) -> None:
    """Log a message with severity 'FINE'."""
    if self.isEnabledFor(FINE):
        self._log(FINE, message, args, **kwargs)


# Attach methods to Logger class
logging.Logger.verbose = verbose  # type: ignore[attr-defined]
logging.Logger.detail = detail  # type: ignore[attr-defined]
logging.Logger.trace = trace  # type: ignore[attr-defined]
logging.Logger.fine = fine  # type: ignore[attr-defined]


def setup_logging(verbosity: int = 0, logger_name: Optional[str] = None) -> logging.Logger:
    """
    Configure logging based on verbosity level.

    Parameters
    ----------
    verbosity : int
        Number of -v flags (0-5). Maps to logging levels:
        0 = INFO (20), 1 = VERBOSE (18), 2 = DETAIL (16),
        3 = TRACE (14), 4 = FINE (12), 5+ = DEBUG (10)
    logger_name : str, optional
        Name for the logger. If None, uses root logger.

    Returns
    -------
    logging.Logger
        Configured logger instance.
    """
    level_map = {
        0: logging.INFO,  # 20
        1: VERBOSE,  # 18
        2: DETAIL,  # 16
        3: TRACE,  # 14
        4: FINE,  # 12
    }

    # For 5 or more -v flags, use DEBUG
    level = level_map.get(verbosity, logging.DEBUG)

    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        stream=sys.stderr,
        force=True,
    )

    logger = logging.getLogger(logger_name)
    return logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance with custom logging methods.

    Parameters
    ----------
    name : str
        Logger name (typically __name__).

    Returns
    -------
    logging.Logger
        Logger instance with custom methods.
    """
    return logging.getLogger(name)
