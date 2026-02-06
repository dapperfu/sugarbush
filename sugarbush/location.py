"""Location resolution supporting multiple input formats."""

import re
from typing import Optional

import requests

from sugarbush.cache import Cache
from sugarbush.logging_config import get_logger
from sugarbush.weather.models import WeatherPoint

logger = get_logger(__name__)

# OpenStreetMap Nominatim API (FOSS, no API key required)
NOMINATIM_BASE_URL = "https://nominatim.openstreetmap.org/search"


def parse_coordinates(location_input: str) -> Optional[tuple[float, float]]:
    """
    Parse latitude and longitude from input string.

    Parameters
    ----------
    location_input : str
        Location input in format "lat,lon" or "lat, lon".

    Returns
    -------
    tuple, optional
        (latitude, longitude) tuple, or None if parsing fails.
    """
    # Remove whitespace and try to match coordinate pattern
    cleaned = location_input.strip()
    pattern = r"^(-?\d+\.?\d*)\s*,\s*(-?\d+\.?\d*)$"
    match = re.match(pattern, cleaned)
    if match:
        try:
            lat = float(match.group(1))
            lon = float(match.group(2))
            # Validate coordinate ranges
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                return (lat, lon)
        except ValueError:
            pass
    return None


def geocode_location(location_input: str, user_agent: str = "SugarBushTool/0.1.0") -> Optional[WeatherPoint]:
    """
    Geocode a location using OpenStreetMap Nominatim.

    Parameters
    ----------
    location_input : str
        Location input (city, state, ZIP code, etc.).
    user_agent : str
        User-Agent string for API requests.

    Returns
    -------
    WeatherPoint, optional
        WeatherPoint object with coordinates, or None if geocoding fails.
    """
    try:
        params = {
            "q": location_input,
            "format": "json",
            "limit": 1,
            "addressdetails": 1,
        }
        headers = {"User-Agent": user_agent}

        logger.detail(f"Geocoding location: {location_input}")
        response = requests.get(NOMINATIM_BASE_URL, params=params, headers=headers, timeout=10)
        response.raise_for_status()

        data = response.json()
        if not data:
            logger.warning(f"No results found for location: {location_input}")
            return None

        result = data[0]
        lat = float(result["lat"])
        lon = float(result["lon"])

        # Extract location details
        address = result.get("address", {})
        name = address.get("city") or address.get("town") or address.get("village") or address.get("county")
        state = address.get("state")
        country = address.get("country")

        logger.verbose(f"Geocoded '{location_input}' to {lat},{lon} ({name}, {state})")

        return WeatherPoint(
            latitude=lat,
            longitude=lon,
            name=name,
            state=state,
            country=country,
        )
    except requests.RequestException as e:
        logger.error(f"Failed to geocode location '{location_input}': {e}")
        return None
    except (KeyError, ValueError, IndexError) as e:
        logger.error(f"Unexpected response format from geocoding service: {e}")
        return None


def resolve_location(
    location_input: str, cache: Optional[Cache] = None, user_agent: str = "SugarBushTool/0.1.0"
) -> Optional[WeatherPoint]:
    """
    Resolve location input to WeatherPoint.

    Supports multiple input formats:
    - Latitude/Longitude: "44.2619,-72.5806" or "44.2619, -72.5806"
    - City, State: "Montpelier, VT"
    - ZIP code: "05602"

    Parameters
    ----------
    location_input : str
        Location input in any supported format.
    cache : Cache, optional
        Cache instance for storing/retrieving location data.
    user_agent : str
        User-Agent string for API requests.

    Returns
    -------
    WeatherPoint, optional
        WeatherPoint object with coordinates, or None if resolution fails.
    """
    if not location_input or not location_input.strip():
        logger.error("Empty location input")
        return None

    location_input = location_input.strip()

    # Check cache first
    if cache:
        cached = cache.get_location(location_input)
        if cached:
            logger.detail(f"Using cached location data for: {location_input}")
            return WeatherPoint(
                latitude=cached["latitude"],
                longitude=cached["longitude"],
                name=cached.get("name"),
                state=cached.get("state"),
                country=cached.get("country"),
            )

    # Try parsing as coordinates first
    coords = parse_coordinates(location_input)
    if coords:
        lat, lon = coords
        logger.verbose(f"Parsed coordinates: {lat},{lon}")
        point = WeatherPoint(latitude=lat, longitude=lon)

        # Cache the result
        if cache:
            cache.set_location(
                location_input,
                {
                    "latitude": lat,
                    "longitude": lon,
                    "name": None,
                    "state": None,
                    "country": None,
                },
            )

        return point

    # Try geocoding
    point = geocode_location(location_input, user_agent)
    if point and cache:
        # Cache the geocoded result
        cache.set_location(
            location_input,
            {
                "latitude": point.latitude,
                "longitude": point.longitude,
                "name": point.name,
                "state": point.state,
                "country": point.country,
            },
        )

    return point
