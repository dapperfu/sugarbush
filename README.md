# Sugar Bush Timing Tool

A Python CLI tool to determine ideal times for maple sugaring based on weather conditions. The tool analyzes historical weather patterns and monitors current conditions to identify when temperatures are >40°F during the day and below freezing (<32°F) at night.

## Features

- **Historical Analysis**: Analyzes historical weather data (February-April) to identify patterns and estimate ideal timing
- **Current Monitoring**: Checks current weather conditions and alerts when ideal conditions are detected
- **Multiple Location Input**: Support for latitude/longitude, city/state, and ZIP code
- **Local Caching**: SQLite-based caching to reduce API calls
- **Configurable Thresholds**: Customize temperature thresholds via configuration file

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

## Requirements

- Python 3.10+
- UV package manager

## License

MIT
