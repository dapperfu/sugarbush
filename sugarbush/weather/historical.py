"""Historical weather data from Open-Meteo API with NOAA GHCN fallback."""

from datetime import date, timedelta
from typing import Optional

import requests

from sugarbush.cache import Cache
from sugarbush.logging_config import get_logger
from sugarbush.retry import retry_request
from sugarbush.weather.models import DailyWeather, WeatherPoint

logger = get_logger(__name__)


class HistoricalWeatherClient:
    """Client for fetching historical weather data using Open-Meteo API."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_token: Optional[str] = None,
        cache: Optional[Cache] = None,
    ) -> None:
        """
        Initialize historical weather client.

        Parameters
        ----------
        base_url : str, optional
            Base URL for Open-Meteo API (default: archive-api.open-meteo.com).
        api_token : str, optional
            API token (not required for Open-Meteo, kept for compatibility).
        cache : Cache, optional
            Cache instance for storing/retrieving weather data.
        """
        self.base_url = (base_url or "https://archive-api.open-meteo.com/v1/archive").rstrip("/")
        self.cache = cache

    def _fetch_from_open_meteo(
        self, point: WeatherPoint, start_date: date, end_date: date
    ) -> Optional[list[DailyWeather]]:
        """
        Fetch historical weather data from Open-Meteo API.

        Parameters
        ----------
        point : WeatherPoint
            Location point.
        start_date : date
            Start date for historical data.
        end_date : date
            End date for historical data.

        Returns
        -------
        list, optional
            List of DailyWeather objects, or None if request fails.
        """
        try:
            logger.verbose(
                f"Fetching historical data from Open-Meteo for {point.latitude},{point.longitude} "
                f"from {start_date} to {end_date}"
            )

            # Open-Meteo API parameters
            params = {
                "latitude": point.latitude,
                "longitude": point.longitude,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "daily": "temperature_2m_max,temperature_2m_min",
                "temperature_unit": "fahrenheit",  # Request Fahrenheit directly
                "timezone": "auto",
            }

            @retry_request
            def fetch_data() -> requests.Response:
                return requests.get(f"{self.base_url}", params=params, timeout=30)

            response = fetch_data()
            response.raise_for_status()
            data = response.json()

            # Parse Open-Meteo response
            if "daily" not in data:
                logger.warning("Open-Meteo response missing 'daily' key")
                return None

            daily_data = data["daily"]
            dates = daily_data.get("time", [])
            max_temps = daily_data.get("temperature_2m_max", [])
            min_temps = daily_data.get("temperature_2m_min", [])

            if not dates or len(dates) != len(max_temps) or len(dates) != len(min_temps):
                logger.warning("Open-Meteo response has mismatched data arrays")
                return None

            # Convert to DailyWeather objects
            daily_weather = []
            for i, date_str in enumerate(dates):
                try:
                    day = date.fromisoformat(date_str)
                    if start_date <= day <= end_date:
                        max_temp = max_temps[i] if max_temps[i] is not None else None
                        min_temp = min_temps[i] if min_temps[i] is not None else None

                        if max_temp is not None and min_temp is not None:
                            daily_weather.append(
                                DailyWeather(
                                    date=day,
                                    high_temp_f=float(max_temp),
                                    low_temp_f=float(min_temp),
                                    conditions=None,
                                )
                            )
                except (ValueError, TypeError, IndexError) as e:
                    logger.detail(f"Skipping date due to parsing error: {e}")
                    continue

            # Sort by date
            daily_weather.sort(key=lambda x: x.date)

            logger.verbose(f"Retrieved {len(daily_weather)} days of historical data from Open-Meteo")
            return daily_weather if daily_weather else None

        except requests.RequestException as e:
            logger.error(f"Failed to fetch data from Open-Meteo: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error fetching from Open-Meteo: {e}")
            return None

    def _fetch_from_noaa_ghcn(
        self, point: WeatherPoint, start_date: date, end_date: date
    ) -> Optional[list[DailyWeather]]:
        """
        Fetch historical weather data from NOAA GHCN Daily (fallback method).

        Note: This is a placeholder implementation. Full GHCN integration would require:
        - Finding nearest GHCN station to coordinates
        - Downloading station inventory
        - Downloading daily data CSV files
        - Parsing CSV format

        Parameters
        ----------
        point : WeatherPoint
            Location point.
        start_date : date
            Start date for historical data.
        end_date : date
            End date for historical data.

        Returns
        -------
        list, optional
            List of DailyWeather objects, or None if request fails.
        """
        logger.warning(
            "NOAA GHCN Daily fallback not yet fully implemented. "
            "This would require station lookup and CSV parsing."
        )
        # TODO: Implement full GHCN integration:
        # 1. Query GHCN station inventory to find nearest station
        # 2. Download daily data CSV for the station and date range
        # 3. Parse CSV to extract TMAX/TMIN values
        # 4. Convert to DailyWeather objects
        return None

    def get_historical_weather(
        self, point: WeatherPoint, start_date: date, end_date: date, zip_code: Optional[str] = None
    ) -> Optional[list[DailyWeather]]:
        """
        Get historical weather data for a location and date range.

        Parameters
        ----------
        point : WeatherPoint
            Location point.
        start_date : date
            Start date for historical data.
        end_date : date
            End date for historical data.
        zip_code : str, optional
            ZIP code for the location (helps with noaa-sdk lookup).

        Returns
        -------
        list, optional
            List of DailyWeather objects, or None if request fails.
        """
        # Check cache
        cache_key = f"{point.latitude},{point.longitude}"
        start_str = start_date.isoformat()
        end_str = end_date.isoformat()

        if self.cache:
            cached = self.cache.get_weather(cache_key, start_str, end_str, "historical")
            if cached:
                logger.verbose("Using cached historical weather data")
                return [
                    DailyWeather(
                        date=date.fromisoformat(item["date"]),
                        high_temp_f=item["high_temp_f"],
                        low_temp_f=item["low_temp_f"],
                        conditions=item.get("conditions"),
                    )
                    for item in cached
                ]

        # Fetch data from Open-Meteo (primary source)
        result = self._fetch_from_open_meteo(point, start_date, end_date)
        
        # Fallback to NOAA GHCN if Open-Meteo fails
        if not result:
            logger.verbose("Open-Meteo failed, attempting NOAA GHCN fallback")
            result = self._fetch_from_noaa_ghcn(point, start_date, end_date)
        if result:
            # Cache the result
            if self.cache:
                cache_data = [
                    {
                        "date": dw.date.isoformat(),
                        "high_temp_f": dw.high_temp_f,
                        "low_temp_f": dw.low_temp_f,
                        "conditions": dw.conditions,
                    }
                    for dw in result
                ]
                # Historical data never expires - set TTL to 0 (permanent)
                self.cache.set_weather(
                    cache_key, start_str, end_str, cache_data, "historical", ttl_hours=0
                )
            return result

        logger.warning(
            f"Historical weather data not available for {point} "
            f"from {start_date} to {end_date}."
        )
        return []

    def get_seasonal_weather(
        self,
        point: WeatherPoint,
        year: int,
        season_months: tuple[int, ...] = (2, 3, 4),
        zip_code: Optional[str] = None,
    ) -> Optional[list[DailyWeather]]:
        """
        Get historical weather data for sugaring season (Feb-Apr).

        Parameters
        ----------
        point : WeatherPoint
            Location point.
        year : int
            Year to fetch data for.
        season_months : tuple
            Months to include (default: February, March, April).
        zip_code : str, optional
            ZIP code for the location (helps with noaa-sdk lookup).

        Returns
        -------
        list, optional
            List of DailyWeather objects for the season, or None if request fails.
        """
        # Calculate date range for the season
        start_date = date(year, min(season_months), 1)
        # Get last day of last month
        last_month = max(season_months)
        if last_month == 12:
            end_date = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            end_date = date(year, last_month + 1, 1) - timedelta(days=1)

        logger.verbose(f"Fetching seasonal weather for {year}: {start_date} to {end_date}")
        return self.get_historical_weather(point, start_date, end_date, zip_code)
