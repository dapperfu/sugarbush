"""Current weather data from weather.gov API."""

import time
from datetime import date, datetime
from typing import Optional

from sugarbush.cache import Cache
from sugarbush.logging_config import get_logger
from sugarbush.retry import retry_request
from sugarbush.weather.models import DailyWeather, HourlyWeather, WeatherPoint

logger = get_logger(__name__)


class CurrentWeatherClient:
    """Client for fetching current weather data from weather.gov API."""

    def __init__(
        self,
        base_url: str = "https://api.weather.gov",
        user_agent: str = "SugarBushTool/0.1.0",
        cache: Optional[Cache] = None,
    ) -> None:
        """
        Initialize current weather client.

        Parameters
        ----------
        base_url : str
            Base URL for weather.gov API.
        user_agent : str
            User-Agent string for API requests (required by weather.gov).
        cache : Cache, optional
            Cache instance for storing/retrieving weather data.
        """
        self.base_url = base_url.rstrip("/")
        self.user_agent = user_agent
        self.cache = cache
        self.headers = {"User-Agent": user_agent}

    def _get_gridpoint(self, point: WeatherPoint) -> Optional[dict]:
        """
        Get gridpoint metadata for a location.

        Parameters
        ----------
        point : WeatherPoint
            Location point.

        Returns
        -------
        dict, optional
            Gridpoint metadata, or None if request fails.
        """
        url = f"{self.base_url}/points/{point.latitude},{point.longitude}"
        logger.detail(f"Fetching gridpoint for {point.latitude},{point.longitude}")

        try:
            response = retry_request("GET", url, headers=self.headers)
            data = response.json()
            return data
        except Exception as e:
            logger.error(f"Failed to get gridpoint: {e}")
            return None

    def _get_hourly_forecast(self, forecast_url: str) -> Optional[list[dict]]:
        """
        Get hourly forecast data.

        Parameters
        ----------
        forecast_url : str
            URL to hourly forecast endpoint.

        Returns
        -------
        list, optional
            List of hourly forecast periods, or None if request fails.
        """
        logger.detail(f"Fetching hourly forecast from {forecast_url}")

        try:
            # Rate limiting: 1 second delay between requests
            time.sleep(1)

            response = retry_request("GET", forecast_url, headers=self.headers)
            data = response.json()
            return data.get("properties", {}).get("periods", [])
        except Exception as e:
            logger.error(f"Failed to get hourly forecast: {e}")
            return None

    def get_current_weather(self, point: WeatherPoint) -> Optional[list[HourlyWeather]]:
        """
        Get current weather data for a location.

        Parameters
        ----------
        point : WeatherPoint
            Location point.

        Returns
        -------
        list, optional
            List of HourlyWeather objects, or None if request fails.
        """
        # Check cache
        cache_key = f"{point.latitude},{point.longitude}"
        today = date.today().isoformat()
        if self.cache:
            cached = self.cache.get_weather(cache_key, today, today, "current")
            if cached:
                logger.verbose("Using cached current weather data")
                return [
                    HourlyWeather(
                        timestamp=datetime.fromisoformat(item["timestamp"].replace("Z", "+00:00")),
                        temperature_f=item["temperature_f"],
                        conditions=item.get("conditions"),
                    )
                    for item in cached
                ]

        # Get gridpoint
        gridpoint_data = self._get_gridpoint(point)
        if not gridpoint_data:
            return None

        # Get forecast URL
        forecast_hourly_url = gridpoint_data.get("properties", {}).get("forecastHourly")
        if not forecast_hourly_url:
            logger.error("No forecastHourly URL in gridpoint data")
            return None

        # Get hourly forecast
        periods = self._get_hourly_forecast(forecast_hourly_url)
        if not periods:
            return None

        # Parse hourly weather data
        hourly_weather = []
        for period in periods:
            try:
                timestamp_str = period.get("startTime", "")
                if timestamp_str:
                    # Parse ISO format timestamp
                    timestamp = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                    temp_f = period.get("temperature")
                    conditions = period.get("shortForecast")

                    if temp_f is not None:
                        hourly_weather.append(
                            HourlyWeather(
                                timestamp=timestamp,
                                temperature_f=float(temp_f),
                                conditions=conditions,
                            )
                        )
            except (ValueError, KeyError, TypeError) as e:
                logger.warning(f"Failed to parse forecast period: {e}")
                continue

        # Cache the result
        if self.cache and hourly_weather:
            cache_data = [
                {
                    "timestamp": hw.timestamp.isoformat(),
                    "temperature_f": hw.temperature_f,
                    "conditions": hw.conditions,
                }
                for hw in hourly_weather
            ]
            self.cache.set_weather(cache_key, today, today, cache_data, "current", ttl_hours=1)

        return hourly_weather

    def get_daily_weather(self, point: WeatherPoint) -> Optional[list[DailyWeather]]:
        """
        Get daily weather data for a location (aggregated from hourly).

        Parameters
        ----------
        point : WeatherPoint
            Location point.

        Returns
        -------
        list, optional
            List of DailyWeather objects, or None if request fails.
        """
        hourly = self.get_current_weather(point)
        if not hourly:
            return None

        # Group by date and find high/low for each day
        daily_data: dict[date, list[float]] = {}
        for hw in hourly:
            day = hw.timestamp.date()
            if day not in daily_data:
                daily_data[day] = []
            daily_data[day].append(hw.temperature_f)

        daily_weather = []
        for day, temps in daily_data.items():
            if temps:
                daily_weather.append(
                    DailyWeather(
                        date=day,
                        high_temp_f=max(temps),
                        low_temp_f=min(temps),
                        conditions=None,  # Could aggregate from hourly if needed
                    )
                )

        return daily_weather
