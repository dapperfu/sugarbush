"""Historical weather data from NOAA Climate API."""

import time
from datetime import date, datetime, timedelta
from typing import Optional

from sugarbush.cache import Cache
from sugarbush.logging_config import get_logger
from sugarbush.retry import retry_request
from sugarbush.weather.models import DailyWeather, WeatherPoint

logger = get_logger(__name__)


class HistoricalWeatherClient:
    """Client for fetching historical weather data."""

    def __init__(
        self,
        base_url: str = "https://www.ncei.noaa.gov/cdo-web/api/v2",
        api_token: Optional[str] = None,
        cache: Optional[Cache] = None,
    ) -> None:
        """
        Initialize historical weather client.

        Parameters
        ----------
        base_url : str
            Base URL for NOAA Climate Data API.
        api_token : str, optional
            API token for NOAA Climate Data API (may be required for some endpoints).
        cache : Cache, optional
            Cache instance for storing/retrieving weather data.
        """
        self.base_url = base_url.rstrip("/")
        self.api_token = api_token
        self.cache = cache
        self.headers = {}
        if api_token:
            self.headers["token"] = api_token

    def _get_station_id(self, point: WeatherPoint) -> Optional[str]:
        """
        Get nearest weather station ID for a location.

        This is a simplified implementation. In practice, you would query
        the NOAA API for stations near the coordinates.

        Parameters
        ----------
        point : WeatherPoint
            Location point.

        Returns
        -------
        str, optional
            Station ID, or None if not found.
        """
        # For now, we'll use a fallback approach
        # In a full implementation, you would query the stations endpoint
        logger.warning("Station ID lookup not fully implemented. Using fallback method.")
        return None

    def _fetch_from_weather_gov_archive(
        self, point: WeatherPoint, start_date: date, end_date: date
    ) -> Optional[list[DailyWeather]]:
        """
        Fetch historical data using weather.gov archive (fallback method).

        This uses weather.gov's historical data endpoints as a fallback
        when NOAA Climate API is not available.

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
        # Note: weather.gov doesn't have a direct historical API
        # This is a placeholder for future implementation
        # Could use third-party FOSS services or web scraping as fallback
        logger.warning("Historical data from weather.gov archive not yet implemented")
        return None

    def get_historical_weather(
        self, point: WeatherPoint, start_date: date, end_date: date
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

        # Try to get station ID
        station_id = self._get_station_id(point)
        if not station_id:
            # Fallback to weather.gov archive method
            logger.verbose("No station ID found, using fallback method")
            result = self._fetch_from_weather_gov_archive(point, start_date, end_date)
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
                    self.cache.set_weather(cache_key, start_str, end_str, cache_data, "historical", ttl_hours=24 * 7)
                return result

        # For now, return empty list if no data source is available
        # In a production implementation, you would:
        # 1. Query NOAA stations endpoint to find nearest station
        # 2. Query NOAA data endpoint for that station
        # 3. Parse the response into DailyWeather objects
        logger.warning(
            f"Historical weather data not available for {point} "
            f"from {start_date} to {end_date}. "
            "NOAA Climate API integration requires station lookup."
        )
        return []

    def get_seasonal_weather(
        self, point: WeatherPoint, year: int, season_months: tuple[int, ...] = (2, 3, 4)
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
        return self.get_historical_weather(point, start_date, end_date)
