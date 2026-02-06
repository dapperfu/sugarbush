"""Historical weather data from NOAA API using noaa-sdk."""

from datetime import date, datetime, timedelta
from typing import Optional

try:
    from noaa_sdk import NOAA
except ImportError:
    NOAA = None  # type: ignore[assignment, misc]

from sugarbush.cache import Cache
from sugarbush.logging_config import get_logger
from sugarbush.weather.models import DailyWeather, WeatherPoint

logger = get_logger(__name__)


class HistoricalWeatherClient:
    """Client for fetching historical weather data using noaa-sdk."""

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
            Base URL (not used with noaa-sdk, kept for compatibility).
        api_token : str, optional
            API token (not required for noaa-sdk, kept for compatibility).
        cache : Cache, optional
            Cache instance for storing/retrieving weather data.
        """
        if NOAA is None:
            raise ImportError(
                "noaa-sdk is required for historical weather data. "
                "Install with: pip install noaa-sdk"
            )
        self.noaa = NOAA()
        self.cache = cache

    def _get_observations_from_noaa(
        self, point: WeatherPoint, start_date: date, end_date: date, zip_code: Optional[str] = None
    ) -> Optional[list[DailyWeather]]:
        """
        Fetch historical observations using noaa-sdk.

        Parameters
        ----------
        point : WeatherPoint
            Location point.
        start_date : date
            Start date for historical data.
        end_date : date
            End date for historical data.
        zip_code : str, optional
            ZIP code for the location (preferred for noaa-sdk).

        Returns
        -------
        list, optional
            List of DailyWeather objects, or None if request fails.
        """
        try:
            logger.verbose(
                f"Fetching observations from NOAA for {point.latitude},{point.longitude} "
                f"from {start_date} to {end_date}"
            )

            # Get observations - noaa-sdk get_observations typically uses postal code
            # Try with ZIP code if available, otherwise use coordinates as string
            location_input = zip_code if zip_code else f"{point.latitude},{point.longitude}"

            # Format dates as strings for noaa-sdk (format: '%Y-%m-%d')
            start_str = start_date.strftime("%Y-%m-%d")
            end_str = end_date.strftime("%Y-%m-%d")

            # get_observations returns a generator, convert to list
            # Pass start and end as date strings for historical data
            observations_gen = self.noaa.get_observations(
                location_input, "US", start=start_str, end=end_str
            )
            observations = list(observations_gen) if observations_gen else []

            if not observations:
                logger.warning(f"No observations returned from NOAA for {point}")
                return None

            # Group observations by date and extract min/max temperatures
            daily_data: dict[date, list[float]] = {}
            for obs in observations:
                try:
                    # Parse observation timestamp
                    obs_time = obs.get("timestamp")
                    if not obs_time:
                        continue

                    # Parse timestamp (format may vary)
                    if isinstance(obs_time, str):
                        obs_dt = datetime.fromisoformat(obs_time.replace("Z", "+00:00"))
                    else:
                        obs_dt = obs_time

                    obs_date = obs_dt.date()
                    if not (start_date <= obs_date <= end_date):
                        continue

                    # Extract temperature (noaa-sdk returns Celsius, convert to Fahrenheit)
                    temp_c = obs.get("temperature", {}).get("value")
                    if temp_c is not None:
                        # Convert Celsius to Fahrenheit
                        temp_f = (float(temp_c) * 9 / 5) + 32
                        if obs_date not in daily_data:
                            daily_data[obs_date] = []
                        daily_data[obs_date].append(temp_f)
                except (ValueError, KeyError, TypeError) as e:
                    logger.detail(f"Skipping observation due to parsing error: {e}")
                    continue

            # Convert to DailyWeather objects
            daily_weather = []
            for day, temps in daily_data.items():
                if temps:
                    daily_weather.append(
                        DailyWeather(
                            date=day,
                            high_temp_f=max(temps),
                            low_temp_f=min(temps),
                            conditions=None,
                        )
                    )

            # Sort by date
            daily_weather.sort(key=lambda x: x.date)

            logger.verbose(f"Retrieved {len(daily_weather)} days of historical data")
            return daily_weather if daily_weather else None

        except Exception as e:
            logger.error(f"Failed to fetch observations from NOAA: {e}")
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

        # Fetch observations using noaa-sdk
        result = self._get_observations_from_noaa(point, start_date, end_date, zip_code)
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
