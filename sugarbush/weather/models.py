"""Weather data models for representing weather information."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional


@dataclass
class WeatherPoint:
    """Represents a geographic location with coordinates."""

    latitude: float
    longitude: float
    name: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None

    def __str__(self) -> str:
        """Return string representation of the location."""
        if self.name:
            parts = [self.name]
            if self.state:
                parts.append(self.state)
            return ", ".join(parts)
        return f"{self.latitude},{self.longitude}"


@dataclass
class DailyWeather:
    """Represents daily weather data."""

    date: date
    high_temp_f: float
    low_temp_f: float
    conditions: Optional[str] = None

    @property
    def high_temp_c(self) -> float:
        """Convert high temperature from Fahrenheit to Celsius."""
        return (self.high_temp_f - 32) * 5 / 9

    @property
    def low_temp_c(self) -> float:
        """Convert low temperature from Fahrenheit to Celsius."""
        return (self.low_temp_f - 32) * 5 / 9

    def __str__(self) -> str:
        """Return string representation of daily weather."""
        return f"{self.date}: High {self.high_temp_f}°F / Low {self.low_temp_f}°F"


@dataclass
class HourlyWeather:
    """Represents hourly weather data."""

    timestamp: datetime
    temperature_f: float
    conditions: Optional[str] = None

    @property
    def temperature_c(self) -> float:
        """Convert temperature from Fahrenheit to Celsius."""
        return (self.temperature_f - 32) * 5 / 9

    def __str__(self) -> str:
        """Return string representation of hourly weather."""
        return f"{self.timestamp}: {self.temperature_f}°F"


@dataclass
class IdealConditions:
    """Represents whether ideal sugaring conditions are met."""

    date: date
    day_ideal: bool
    night_ideal: bool
    day_temp_f: float
    night_temp_f: float
    day_threshold_f: float = 40.0
    night_threshold_f: float = 32.0

    @property
    def is_ideal(self) -> bool:
        """Check if both day and night conditions are ideal."""
        return self.day_ideal and self.night_ideal

    @property
    def day_temp_c(self) -> float:
        """Convert day temperature from Fahrenheit to Celsius."""
        return (self.day_temp_f - 32) * 5 / 9

    @property
    def night_temp_c(self) -> float:
        """Convert night temperature from Fahrenheit to Celsius."""
        return (self.night_temp_f - 32) * 5 / 9

    @property
    def day_threshold_c(self) -> float:
        """Convert day threshold from Fahrenheit to Celsius."""
        return (self.day_threshold_f - 32) * 5 / 9

    @property
    def night_threshold_c(self) -> float:
        """Convert night threshold from Fahrenheit to Celsius."""
        return (self.night_threshold_f - 32) * 5 / 9

    def __str__(self) -> str:
        """Return string representation of ideal conditions."""
        status = "IDEAL" if self.is_ideal else "NOT IDEAL"
        return (
            f"{self.date}: {status} - "
            f"Day: {self.day_temp_f}°F ({'✓' if self.day_ideal else '✗'}), "
            f"Night: {self.night_temp_f}°F ({'✓' if self.night_ideal else '✗'})"
        )
