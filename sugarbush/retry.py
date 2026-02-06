"""Retry logic with exponential backoff for API calls."""

import time
from functools import wraps
from typing import Any, Callable, TypeVar

import requests

from sugarbush.logging_config import get_logger

logger = get_logger(__name__)

T = TypeVar("T")

# Default retry configuration
DEFAULT_MAX_RETRIES = 3
DEFAULT_BASE_DELAY = 1.0  # seconds
DEFAULT_MAX_DELAY = 60.0  # seconds
DEFAULT_BACKOFF_FACTOR = 2.0


def retry_with_backoff(
    max_retries: int = DEFAULT_MAX_RETRIES,
    base_delay: float = DEFAULT_BASE_DELAY,
    max_delay: float = DEFAULT_MAX_DELAY,
    backoff_factor: float = DEFAULT_BACKOFF_FACTOR,
    exceptions: tuple[type[Exception], ...] = (requests.RequestException,),
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """
    Decorator for retrying function calls with exponential backoff.

    Parameters
    ----------
    max_retries : int
        Maximum number of retry attempts.
    base_delay : float
        Initial delay in seconds.
    max_delay : float
        Maximum delay in seconds.
    backoff_factor : float
        Multiplier for exponential backoff.
    exceptions : tuple
        Tuple of exception types to catch and retry.

    Returns
    -------
    Callable
        Decorated function with retry logic.
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            delay = base_delay
            last_exception: Exception | None = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        logger.verbose(
                            f"Attempt {attempt + 1}/{max_retries + 1} failed for {func.__name__}: {e}. "
                            f"Retrying in {delay:.1f}s..."
                        )
                        time.sleep(delay)
                        delay = min(delay * backoff_factor, max_delay)
                    else:
                        logger.error(f"All {max_retries + 1} attempts failed for {func.__name__}: {e}")

            # If we get here, all retries failed
            if last_exception:
                raise last_exception
            raise RuntimeError(f"Function {func.__name__} failed after {max_retries + 1} attempts")

        return wrapper

    return decorator


def retry_request(
    method: str,
    url: str,
    max_retries: int = DEFAULT_MAX_RETRIES,
    base_delay: float = DEFAULT_BASE_DELAY,
    max_delay: float = DEFAULT_MAX_DELAY,
    backoff_factor: float = DEFAULT_BACKOFF_FACTOR,
    **kwargs: Any,
) -> requests.Response:
    """
    Make an HTTP request with retry logic.

    Parameters
    ----------
    method : str
        HTTP method (GET, POST, etc.).
    url : str
        Request URL.
    max_retries : int
        Maximum number of retry attempts.
    base_delay : float
        Initial delay in seconds.
    max_delay : float
        Maximum delay in seconds.
    backoff_factor : float
        Multiplier for exponential backoff.
    **kwargs : Any
        Additional arguments to pass to requests.request().

    Returns
    -------
    requests.Response
        Response object.

    Raises
    ------
    requests.RequestException
        If all retry attempts fail.
    """
    delay = base_delay
    last_exception: Exception | None = None

    for attempt in range(max_retries + 1):
        try:
            logger.trace(f"Making {method} request to {url} (attempt {attempt + 1}/{max_retries + 1})")
            response = requests.request(method, url, timeout=30, **kwargs)
            response.raise_for_status()
            return response
        except requests.RequestException as e:
            last_exception = e
            if attempt < max_retries:
                logger.verbose(
                    f"Request failed (attempt {attempt + 1}/{max_retries + 1}): {e}. "
                    f"Retrying in {delay:.1f}s..."
                )
                time.sleep(delay)
                delay = min(delay * backoff_factor, max_delay)
            else:
                logger.error(f"All {max_retries + 1} request attempts failed: {e}")

    # If we get here, all retries failed
    if last_exception:
        raise last_exception
    raise RuntimeError(f"Request to {url} failed after {max_retries + 1} attempts")
