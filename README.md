# Sugar Bush Timing Tool

A Python CLI tool to determine ideal times for maple sugaring based on weather conditions. The tool analyzes historical weather patterns and monitors current conditions to identify when temperatures are >40°F during the day and below freezing (<32°F) at night.

## Features

- **Historical Analysis**: Analyzes historical weather data (February-April) to identify patterns and estimate ideal timing
- **Current Monitoring**: Checks current weather conditions and alerts when ideal conditions are detected
- **Multiple Location Input**: Support for latitude/longitude, city/state, and ZIP code
- **Local Caching**: SQLite-based caching to reduce API calls (historical data cached permanently)
- **Configurable Thresholds**: Customize temperature thresholds via configuration file
- **Rich Table Output**: Beautiful formatted tables showing ideal sugarbushing dates for each year
- **Open-Meteo Integration**: Free historical weather data from 1940 to present (no API key required)

## Installation

1. Install UV (if not already installed):
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

2. Install dependencies:
   ```bash
   make install
   ```

## Usage

### Generate Configuration

First, generate a configuration file:

```bash
make run config generate
```

This creates a `config.toml` file with default settings. Edit it to customize temperature thresholds, location defaults, and other settings.

### Analyze Historical Data

Analyze historical weather patterns for a location:

```bash
make run analyze --location "Montpelier, VT"
```

Or specify the number of years to analyze:

```bash
sugarbush analyze -y 20 --location "Grand Haven, MI"
```

#### Example Output

```
Analyzing historical weather for Grand Haven, Michigan...
Analyzing 20 years of data (February-April)...
Fetching data for 2006...
Fetching data for 2007...
...
Fetching data for 2025...

HISTORICAL ANALYSIS - MULTIPLE YEARS
Years Analyzed: 20
Years with Ideal Conditions: 20
Frequency: 100.0%
Average Start Date: February 21
Average Duration: 1.3 days


               Ideal Sugarbushing Dates by Year               
┏━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━┓
┃ Year ┃ Start Date ┃ End Date ┃ Duration ┃ Total Ideal Days ┃
┡━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━┩
│ 2025 │ Mar 03     │ Apr 07   │  36 days │                7 │
│ 2024 │ Feb 03     │ Mar 24   │  51 days │                9 │
│ 2023 │ Feb 08     │ Apr 02   │  54 days │                8 │
│ 2022 │ Feb 01     │ Apr 17   │  76 days │                8 │
│ 2021 │ Feb 26     │ Apr 21   │  55 days │                7 │
│ 2020 │ Mar 05     │ Apr 22   │  49 days │                6 │
│ 2019 │ Feb 07     │ Apr 01   │  54 days │                9 │
│ 2018 │ Feb 22     │ Apr 21   │  59 days │               15 │
│ 2017 │ Feb 06     │ Mar 23   │  46 days │                5 │
│ 2016 │ Feb 22     │ Apr 03   │  42 days │                5 │
│ 2015 │ Mar 11     │ Apr 04   │  25 days │                8 │
│ 2014 │ Mar 18     │ Apr 16   │  30 days │                5 │
│ 2013 │ Feb 10     │ Apr 21   │  71 days │               10 │
│ 2012 │ Feb 20     │ Mar 10   │  20 days │                3 │
│ 2011 │ Mar 08     │ Apr 01   │  25 days │                8 │
│ 2010 │ Mar 07     │ Mar 25   │  19 days │                4 │
│ 2009 │ Feb 09     │ Mar 30   │  50 days │               10 │
│ 2008 │ Feb 17     │ Apr 02   │  46 days │                9 │
│ 2007 │ Mar 09     │ Apr 14   │  37 days │                7 │
│ 2006 │ Feb 14     │ Mar 27   │  42 days │                3 │
└──────┴────────────┴──────────┴──────────┴──────────────────┘

============================================================
FORECAST FOR CURRENT YEAR
============================================================
Estimated Start Date: February 21, 2026
Estimated End Date: February 22, 2026
Estimated Duration: 1 days

16 days until estimated start of ideal period
```

The table shows:
- **Year**: The year being analyzed
- **Start Date**: First date with ideal conditions
- **End Date**: Last date with ideal conditions  
- **Duration**: Number of days in the ideal period
- **Total Ideal Days**: Total count of ideal days in the season

You can analyze up to 86 years of historical data (back to 1940) using Open-Meteo's free historical weather API.

### Check Current Conditions

Check if current weather conditions are ideal:

```bash
make run check --location "44.2619,-72.5806"
```

### Monitor Conditions

Set up daily monitoring for a location:

```bash
make run monitor --location "Montpelier, VT" --interval 24
```

## Configuration

The tool uses a TOML configuration file (`config.toml`) for settings. Use `make run config generate` to create a template, or `make run config validate` to validate your configuration.

## Development

- **Run tests**: `make test`
- **Lint code**: `make lint`
- **Format code**: `make format`
- **Clean artifacts**: `make clean`

## Data Sources

- **Open-Meteo Historical Weather API**: Primary source for historical weather data (1940-present, free, no API key required)
- **weather.gov API**: Current weather data and forecasts (free, no API key required)
- **NOAA GHCN Daily**: Fallback option for historical data (placeholder implementation)

Historical data is cached permanently (no expiration) since historical weather data never changes.

## Requirements

- Python 3.10+
- UV package manager

## Dependencies

- `click`: CLI framework
- `requests`: HTTP client for API calls
- `rich`: Beautiful terminal tables and formatting
- `tomli` (Python <3.11) or `tomllib` (3.11+): TOML parsing

## License

MIT
