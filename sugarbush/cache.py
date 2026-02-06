"""SQLite-based caching for location and weather data."""

import json
import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from sugarbush.logging_config import get_logger

logger = get_logger(__name__)


class Cache:
    """SQLite-based cache for weather and location data."""

    def __init__(self, cache_path: str = "cache/sugarbush.db", ttl_hours: int = 24) -> None:
        """
        Initialize cache.

        Parameters
        ----------
        cache_path : str
            Path to SQLite database file.
        ttl_hours : int
            Time-to-live for cache entries in hours (0 = no expiration).
        """
        self.cache_path = Path(cache_path)
        self.ttl_hours = ttl_hours
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        with sqlite3.connect(self.cache_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cache (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    expires_at REAL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_expires_at ON cache(expires_at)
                """
            )
            conn.commit()

    def _make_key(self, prefix: str, *args: Any) -> str:
        """
        Create a cache key from prefix and arguments.

        Parameters
        ----------
        prefix : str
            Key prefix (e.g., "location", "weather").
        *args : Any
            Arguments to include in key.

        Returns
        -------
        str
            Cache key.
        """
        parts = [prefix] + [str(arg) for arg in args]
        return ":".join(parts)

    def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache.

        Parameters
        ----------
        key : str
            Cache key.

        Returns
        -------
        Any, optional
            Cached value, or None if not found or expired.
        """
        now = time.time()
        with sqlite3.connect(self.cache_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT value, expires_at FROM cache
                WHERE key = ? AND (expires_at IS NULL OR expires_at > ?)
                """,
                (key, now),
            )
            row = cursor.fetchone()
            if row:
                try:
                    return json.loads(row["value"])
                except json.JSONDecodeError:
                    logger.warning(f"Failed to decode cached value for key: {key}")
                    return None
        return None

    def set(self, key: str, value: Any, ttl_hours: Optional[int] = None) -> None:
        """
        Store value in cache.

        Parameters
        ----------
        key : str
            Cache key.
        value : Any
            Value to cache (must be JSON serializable).
        ttl_hours : int, optional
            Time-to-live in hours. If None, uses instance default.
        """
        now = time.time()
        ttl = ttl_hours if ttl_hours is not None else self.ttl_hours
        expires_at = None if ttl == 0 else now + (ttl * 3600)

        try:
            value_json = json.dumps(value)
        except (TypeError, ValueError) as e:
            logger.error(f"Failed to serialize value for cache key {key}: {e}")
            return

        with sqlite3.connect(self.cache_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO cache (key, value, created_at, expires_at)
                VALUES (?, ?, ?, ?)
                """,
                (key, value_json, now, expires_at),
            )
            conn.commit()

    def delete(self, key: str) -> None:
        """
        Delete value from cache.

        Parameters
        ----------
        key : str
            Cache key to delete.
        """
        with sqlite3.connect(self.cache_path) as conn:
            conn.execute("DELETE FROM cache WHERE key = ?", (key,))
            conn.commit()

    def clear(self) -> None:
        """Clear all cache entries."""
        with sqlite3.connect(self.cache_path) as conn:
            conn.execute("DELETE FROM cache")
            conn.commit()

    def cleanup_expired(self) -> int:
        """
        Remove expired cache entries.

        Returns
        -------
        int
            Number of entries removed.
        """
        now = time.time()
        with sqlite3.connect(self.cache_path) as conn:
            cursor = conn.execute("DELETE FROM cache WHERE expires_at IS NOT NULL AND expires_at <= ?", (now,))
            conn.commit()
            return cursor.rowcount

    def get_location(self, location_input: str) -> Optional[dict[str, Any]]:
        """
        Get cached location data.

        Parameters
        ----------
        location_input : str
            Location input (city, ZIP, or coordinates).

        Returns
        -------
        dict, optional
            Cached location data, or None if not found.
        """
        key = self._make_key("location", location_input)
        return self.get(key)

    def set_location(self, location_input: str, location_data: dict[str, Any]) -> None:
        """
        Cache location data.

        Parameters
        ----------
        location_input : str
            Location input (city, ZIP, or coordinates).
        location_data : dict
            Location data to cache.
        """
        key = self._make_key("location", location_input)
        self.set(key, location_data, ttl_hours=24 * 7)  # Cache locations for 7 days

    def get_weather(
        self, location_key: str, start_date: str, end_date: str, data_type: str = "historical"
    ) -> Optional[list[dict[str, Any]]]:
        """
        Get cached weather data.

        Parameters
        ----------
        location_key : str
            Location identifier.
        start_date : str
            Start date (YYYY-MM-DD).
        end_date : str
            End date (YYYY-MM-DD).
        data_type : str
            Type of weather data ("historical" or "current").

        Returns
        -------
        list, optional
            Cached weather data, or None if not found.
        """
        key = self._make_key("weather", location_key, start_date, end_date, data_type)
        return self.get(key)

    def set_weather(
        self,
        location_key: str,
        start_date: str,
        end_date: str,
        weather_data: list[dict[str, Any]],
        data_type: str = "historical",
        ttl_hours: Optional[int] = None,
    ) -> None:
        """
        Cache weather data.

        Parameters
        ----------
        location_key : str
            Location identifier.
        start_date : str
            Start date (YYYY-MM-DD).
        end_date : str
            End date (YYYY-MM-DD).
        weather_data : list
            Weather data to cache.
        data_type : str
            Type of weather data ("historical" or "current").
        ttl_hours : int, optional
            Time-to-live in hours. If None, uses instance default.
        """
        key = self._make_key("weather", location_key, start_date, end_date, data_type)
        self.set(key, weather_data, ttl_hours=ttl_hours)
