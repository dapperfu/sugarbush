"""Analysis engine for identifying ideal sugaring conditions."""

from datetime import date, datetime, timedelta
from typing import Optional

from sugarbush.logging_config import get_logger
from sugarbush.weather.models import DailyWeather, HourlyWeather, IdealConditions, WeatherPoint

logger = get_logger(__name__)


class AnalysisEngine:
    """Engine for analyzing weather data to identify ideal sugaring conditions."""

    def __init__(
        self,
        day_threshold_f: float = 40.0,
        night_threshold_f: float = 32.0,
    ) -> None:
        """
        Initialize analysis engine.

        Parameters
        ----------
        day_threshold_f : float
            Minimum daytime temperature for ideal conditions (Fahrenheit).
        night_threshold_f : float
            Maximum nighttime temperature for ideal conditions (Fahrenheit).
        """
        self.day_threshold_f = day_threshold_f
        self.night_threshold_f = night_threshold_f

    def check_ideal_conditions(
        self, daily_weather: DailyWeather, hourly_weather: Optional[list[HourlyWeather]] = None
    ) -> IdealConditions:
        """
        Check if weather conditions are ideal for sugaring.

        Parameters
        ----------
        daily_weather : DailyWeather
            Daily weather data.
        hourly_weather : list, optional
            Hourly weather data for more precise day/night separation.

        Returns
        -------
        IdealConditions
            Object indicating whether conditions are ideal.
        """
        if hourly_weather:
            # Use hourly data to determine day/night temperatures
            day_temps = []
            night_temps = []

            for hw in hourly_weather:
                hour = hw.timestamp.hour
                # Consider 6 AM to 6 PM as "day"
                if 6 <= hour < 18:
                    day_temps.append(hw.temperature_f)
                else:
                    night_temps.append(hw.temperature_f)

            day_temp = max(day_temps) if day_temps else daily_weather.high_temp_f
            night_temp = min(night_temps) if night_temps else daily_weather.low_temp_f
        else:
            # Use daily high/low as proxy
            day_temp = daily_weather.high_temp_f
            night_temp = daily_weather.low_temp_f

        day_ideal = day_temp > self.day_threshold_f
        night_ideal = night_temp < self.night_threshold_f

        return IdealConditions(
            date=daily_weather.date,
            day_ideal=day_ideal,
            night_ideal=night_ideal,
            day_temp_f=day_temp,
            night_temp_f=night_temp,
            day_threshold_f=self.day_threshold_f,
            night_threshold_f=self.night_threshold_f,
        )

    def analyze_historical(
        self, historical_data: list[DailyWeather], year: Optional[int] = None
    ) -> dict:
        """
        Analyze historical weather data to identify ideal condition patterns.

        Parameters
        ----------
        historical_data : list
            List of DailyWeather objects.
        year : int, optional
            Year of the data (for grouping).

        Returns
        -------
        dict
            Analysis results with date ranges, statistics, and patterns.
        """
        if not historical_data:
            return {
                "year": year,
                "ideal_ranges": [],
                "total_ideal_days": 0,
                "first_ideal_date": None,
                "last_ideal_date": None,
                "average_start_date": None,
                "average_duration": 0,
            }

        ideal_days: list[IdealConditions] = []
        for daily in historical_data:
            conditions = self.check_ideal_conditions(daily)
            if conditions.is_ideal:
                ideal_days.append(conditions)

        if not ideal_days:
            return {
                "year": year,
                "ideal_ranges": [],
                "total_ideal_days": 0,
                "first_ideal_date": None,
                "last_ideal_date": None,
                "average_start_date": None,
                "average_duration": 0,
            }

        # Find consecutive date ranges
        ideal_ranges: list[dict] = []
        current_range_start: Optional[date] = None
        current_range_end: Optional[date] = None

        ideal_dates = sorted([ic.date for ic in ideal_days])
        for i, ideal_date in enumerate(ideal_dates):
            if current_range_start is None:
                current_range_start = ideal_date
                current_range_end = ideal_date
            elif (ideal_date - current_range_end).days == 1:
                # Consecutive day, extend range
                current_range_end = ideal_date
            else:
                # Gap found, save current range and start new one
                ideal_ranges.append(
                    {
                        "start": current_range_start,
                        "end": current_range_end,
                        "duration_days": (current_range_end - current_range_start).days + 1,
                    }
                )
                current_range_start = ideal_date
                current_range_end = ideal_date

        # Don't forget the last range
        if current_range_start is not None:
            ideal_ranges.append(
                {
                    "start": current_range_start,
                    "end": current_range_end,
                    "duration_days": (current_range_end - current_range_start).days + 1,
                }
            )

        # Calculate statistics
        first_ideal_date = min(ideal_dates)
        last_ideal_date = max(ideal_dates)
        total_ideal_days = len(ideal_days)

        # Average start date (day of year)
        if ideal_ranges:
            start_days = [r["start"].timetuple().tm_yday for r in ideal_ranges]
            avg_start_day = sum(start_days) / len(start_days)
            # Convert back to approximate date (using first year as reference)
            reference_year = ideal_dates[0].year
            avg_start_date = date(reference_year, 1, 1) + timedelta(days=int(avg_start_day) - 1)
        else:
            avg_start_date = None

        # Average duration
        if ideal_ranges:
            durations = [r["duration_days"] for r in ideal_ranges]
            avg_duration = sum(durations) / len(durations)
        else:
            avg_duration = 0

        return {
            "year": year,
            "ideal_ranges": ideal_ranges,
            "total_ideal_days": total_ideal_days,
            "first_ideal_date": first_ideal_date,
            "last_ideal_date": last_ideal_date,
            "average_start_date": avg_start_date,
            "average_duration": avg_duration,
        }

    def analyze_multiple_years(
        self, yearly_data: dict[int, list[DailyWeather]]
    ) -> dict:
        """
        Analyze historical data across multiple years.

        Parameters
        ----------
        yearly_data : dict
            Dictionary mapping years to lists of DailyWeather objects.

        Returns
        -------
        dict
            Aggregated analysis results across all years.
        """
        yearly_analyses = {}
        for year, data in yearly_data.items():
            yearly_analyses[year] = self.analyze_historical(data, year)

        # Aggregate statistics
        all_first_dates = [
            a["first_ideal_date"] for a in yearly_analyses.values() if a["first_ideal_date"]
        ]
        all_avg_durations = [
            a["average_duration"] for a in yearly_analyses.values() if a["average_duration"] > 0
        ]

        avg_start_date = None
        if all_first_dates:
            # Calculate average day of year
            start_days = [d.timetuple().tm_yday for d in all_first_dates]
            avg_start_day = sum(start_days) / len(start_days)
            reference_year = all_first_dates[0].year
            avg_start_date = date(reference_year, 1, 1) + timedelta(days=int(avg_start_day) - 1)

        avg_duration = sum(all_avg_durations) / len(all_avg_durations) if all_avg_durations else 0

        return {
            "yearly_analyses": yearly_analyses,
            "years_analyzed": len(yearly_analyses),
            "years_with_ideal_conditions": sum(
                1 for a in yearly_analyses.values() if a["total_ideal_days"] > 0
            ),
            "average_start_date": avg_start_date,
            "average_duration_days": avg_duration,
            "frequency": len(all_first_dates) / len(yearly_analyses) if yearly_analyses else 0,
        }

    def forecast_current_year(
        self, historical_analysis: dict, current_date: Optional[date] = None
    ) -> dict:
        """
        Generate forecast for current year based on historical patterns.

        Parameters
        ----------
        historical_analysis : dict
            Results from analyze_multiple_years().
        current_date : date, optional
            Current date (defaults to today).

        Returns
        -------
        dict
            Forecast information.
        """
        if current_date is None:
            current_date = date.today()

        avg_start = historical_analysis.get("average_start_date")
        avg_duration = historical_analysis.get("average_duration_days", 0)

        if not avg_start:
            return {
                "forecast_available": False,
                "message": "Insufficient historical data for forecast",
            }

        # Estimate start date for current year
        forecast_start = date(current_date.year, avg_start.month, avg_start.day)
        forecast_end = forecast_start + timedelta(days=int(avg_duration))

        # Check if we're past the forecast period
        is_past = current_date > forecast_end
        is_current = forecast_start <= current_date <= forecast_end

        return {
            "forecast_available": True,
            "estimated_start_date": forecast_start,
            "estimated_end_date": forecast_end,
            "estimated_duration_days": int(avg_duration),
            "is_current_period": is_current,
            "is_past_period": is_past,
            "days_until_start": (forecast_start - current_date).days if not is_past else None,
        }
