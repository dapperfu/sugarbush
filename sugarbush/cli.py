"""Command-line interface for sugar bush timing tool."""

import sys
from datetime import date, datetime
from pathlib import Path
from typing import Optional

import click

from sugarbush.alerts import (
    print_alert,
    print_analysis_results,
    print_forecast,
    print_ideal_dates_table,
    print_status_summary,
)
from sugarbush.analysis import AnalysisEngine
from sugarbush.cache import Cache
from sugarbush.config import (
    ConfigError,
    find_config_file,
    generate_config_template,
    load_config,
    validate_config,
)
from sugarbush.location import resolve_location
from sugarbush.logging_config import setup_logging
from sugarbush.weather.current import CurrentWeatherClient
from sugarbush.weather.historical import HistoricalWeatherClient
from sugarbush.weather.models import WeatherPoint


def count_verbosity(ctx: click.Context, param: click.Parameter, value: int) -> int:
    """Count verbosity flags."""
    return value


@click.group()
@click.option(
    "--config",
    "-c",
    type=click.Path(exists=False),
    default=None,
    help="Path to configuration file (default: config.toml in current directory)",
)
@click.option(
    "--verbose",
    "-v",
    "verbosity",
    count=True,
    callback=count_verbosity,
    help="Increase verbosity (-v, -vv, -vvv, -vvvv)",
)
@click.pass_context
def cli(ctx: click.Context, config: Optional[str], verbosity: int) -> None:
    """Sugar Bush Timing Tool - Determine ideal times for maple sugaring."""
    # Setup logging based on verbosity
    setup_logging(verbosity)

    # Store config path in context
    ctx.ensure_object(dict)
    ctx.obj["config_path"] = config
    ctx.obj["verbosity"] = verbosity


@cli.group("config")
def config_group() -> None:
    """Configuration management commands."""
    pass


@config_group.command("generate")
@click.option(
    "--config",
    "-c",
    type=click.Path(),
    default=None,
    help="Path to configuration file (default: config.toml in current directory)",
)
@click.option(
    "--force",
    is_flag=True,
    help="Overwrite existing configuration file without prompting",
)
def config_generate(config: Optional[str], force: bool) -> None:
    """Generate default configuration file with placeholders for required values."""
    if config is None:
        config_path = Path.cwd() / "config.toml"
    else:
        config_path = Path(config)

    if config_path.exists() and not force:
        if not click.confirm(f"Configuration file exists at {config_path}. Overwrite?"):
            click.echo("Aborted.")
            return

    config_content = generate_config_template()
    config_path.write_text(config_content)

    click.echo(f"Configuration file generated at {config_path}")
    click.echo("Please replace <placeholder> values with actual values if needed.")


@config_group.command("validate")
@click.option(
    "--config",
    "-c",
    type=click.Path(),
    default=None,
    help="Path to configuration file to validate",
)
def config_validate(config: Optional[str]) -> None:
    """Validate configuration file."""
    config_path = find_config_file(config)

    if config_path is None:
        click.echo("Error: Configuration file not found.", err=True)
        click.echo("Use 'config generate' to create one, or specify with --config/-c", err=True)
        sys.exit(1)

    try:
        config_data = load_config(str(config_path))
        validate_config(config_data)
        click.echo(f"Configuration file {config_path} is valid.")
    except ConfigError as e:
        click.echo(f"Error: Configuration file is invalid: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"Error: Failed to validate configuration: {e}", err=True)
        sys.exit(1)


def get_config_and_cache(ctx: click.Context) -> tuple[dict, Cache]:
    """Load configuration and initialize cache."""
    try:
        config = load_config(ctx.obj.get("config_path"))
    except ConfigError as e:
        click.echo(f"Error: {e}", err=True)
        click.echo("Use 'config generate' to create a configuration file.", err=True)
        sys.exit(1)

    cache_config = config.get("cache", {})
    cache = Cache(
        cache_path=cache_config.get("cache_path", "cache/sugarbush.db"),
        ttl_hours=cache_config.get("ttl_hours", 24),
    )

    return config, cache


def get_location(
    location_input: Optional[str], config: dict, cache: Cache
) -> Optional[WeatherPoint]:
    """Resolve location from input or config."""
    if not location_input:
        location_input = config.get("location", {}).get("default_location")

    if not location_input:
        click.echo("Error: No location specified. Use --location or set default_location in config.", err=True)
        sys.exit(1)

    weather_config = config.get("weather", {})
    user_agent = weather_config.get("user_agent", "SugarBushTool/0.1.0")

    point = resolve_location(location_input, cache, user_agent)
    if not point:
        click.echo(f"Error: Failed to resolve location: {location_input}", err=True)
        sys.exit(1)

    return point


@cli.command("analyze")
@click.option(
    "--location",
    "-l",
    type=str,
    default=None,
    help="Location (city/state, ZIP, or lat,lon). Uses config default if not specified.",
)
@click.option(
    "--years",
    "-y",
    type=int,
    default=5,
    help="Number of years to analyze (default: 5)",
)
@click.option(
    "--units",
    type=click.Choice(["F", "C", "both"], case_sensitive=False),
    default="F",
    help="Temperature units (default: F)",
)
@click.pass_context
def analyze(ctx: click.Context, location: Optional[str], years: int, units: str) -> None:
    """Analyze historical weather patterns to estimate ideal sugaring timing."""
    config, cache = get_config_and_cache(ctx)
    point = get_location(location, config, cache)

    weather_config = config.get("weather", {})
    day_threshold = weather_config.get("day_threshold_f", 40.0)
    night_threshold = weather_config.get("night_threshold_f", 32.0)

    analysis_engine = AnalysisEngine(
        day_threshold_f=day_threshold,
        night_threshold_f=night_threshold,
    )

    click.echo(f"Analyzing historical weather for {point}...")
    click.echo(f"Analyzing {years} years of data (February-April)...")

    # Get historical data for each year
    current_year = date.today().year
    yearly_data: dict[int, list] = {}

    historical_client = HistoricalWeatherClient(
        base_url=weather_config.get("open_meteo_base_url", "https://archive-api.open-meteo.com/v1/archive"),
        api_token=weather_config.get("api_token"),  # Not required for Open-Meteo, kept for compatibility
        cache=cache,
    )

    # Extract ZIP code from location input if it was a ZIP code
    zip_code = None
    if location and location.strip().isdigit() and len(location.strip()) == 5:
        zip_code = location.strip()

    for year in range(current_year - years, current_year):
        click.echo(f"Fetching data for {year}...")
        seasonal_data = historical_client.get_seasonal_weather(point, year, zip_code=zip_code)
        if seasonal_data:
            yearly_data[year] = seasonal_data

    if not yearly_data:
        click.echo("Warning: No historical data available.", err=True)
        click.echo("This may be due to NOAA API limitations or missing station data.", err=True)
        sys.exit(1)

    # Analyze the data
    analysis = analysis_engine.analyze_multiple_years(yearly_data)
    use_celsius = units.lower() in ("c", "both")

    # Print results in table format
    print_ideal_dates_table(analysis, use_celsius)

    # Generate and print forecast
    forecast = analysis_engine.forecast_current_year(analysis)
    print_forecast(forecast, use_celsius)


@cli.command("download")
@click.option(
    "--location",
    "-l",
    type=str,
    default=None,
    help="Location (city/state, ZIP, or lat,lon). Uses config default if not specified.",
)
@click.option(
    "--start-year",
    type=int,
    default=None,
    help="Start year for historical data (default: 10 years ago)",
)
@click.option(
    "--end-year",
    type=int,
    default=None,
    help="End year for historical data (default: current year - 1)",
)
@click.pass_context
def download(ctx: click.Context, location: Optional[str], start_year: Optional[int], end_year: Optional[int]) -> None:
    """Download all historical weather data for a location and cache it."""
    config, cache = get_config_and_cache(ctx)
    point = get_location(location, config, cache)

    # Determine year range
    current_year = date.today().year
    if start_year is None:
        start_year = current_year - 10
    if end_year is None:
        end_year = current_year - 1

    if start_year > end_year:
        click.echo("Error: start-year must be less than or equal to end-year", err=True)
        sys.exit(1)

    click.echo(f"Downloading historical weather data for {point}...")
    click.echo(f"Years: {start_year} to {end_year} (February-April for each year)")

    weather_config = config.get("weather", {})
    historical_client = HistoricalWeatherClient(
        base_url=weather_config.get("open_meteo_base_url", "https://archive-api.open-meteo.com/v1/archive"),
        api_token=weather_config.get("api_token"),  # Not required for Open-Meteo, kept for compatibility
        cache=cache,
    )

    # Extract ZIP code from location input if it was a ZIP code
    zip_code = None
    if location and location.strip().isdigit() and len(location.strip()) == 5:
        zip_code = location.strip()

    total_days = 0
    successful_years = 0

    for year in range(start_year, end_year + 1):
        click.echo(f"Downloading data for {year}...")
        seasonal_data = historical_client.get_seasonal_weather(point, year, zip_code=zip_code)
        if seasonal_data:
            successful_years += 1
            total_days += len(seasonal_data)
            click.echo(f"  ✓ Downloaded {len(seasonal_data)} days of data for {year}")
        else:
            click.echo(f"  ✗ No data available for {year}")

    click.echo(f"\nDownload complete!")
    click.echo(f"Successfully downloaded data for {successful_years} years ({total_days} total days)")
    click.echo("Data is now cached and will be used for future analysis.")


@cli.command("check")
@click.option(
    "--location",
    "-l",
    type=str,
    default=None,
    help="Location (city/state, ZIP, or lat,lon). Uses config default if not specified.",
)
@click.option(
    "--units",
    type=click.Choice(["F", "C", "both"], case_sensitive=False),
    default="F",
    help="Temperature units (default: F)",
)
@click.pass_context
def check(ctx: click.Context, location: Optional[str], units: str) -> None:
    """Check current weather conditions for ideal sugaring."""
    config, cache = get_config_and_cache(ctx)
    point = get_location(location, config, cache)

    weather_config = config.get("weather", {})
    day_threshold = weather_config.get("day_threshold_f", 40.0)
    night_threshold = weather_config.get("night_threshold_f", 32.0)

    analysis_engine = AnalysisEngine(
        day_threshold_f=day_threshold,
        night_threshold_f=night_threshold,
    )

    click.echo(f"Checking current weather for {point}...")

    # Get current weather
    current_client = CurrentWeatherClient(
        base_url=weather_config.get("api_base_url", "https://api.weather.gov"),
        user_agent=weather_config.get("user_agent", "SugarBushTool/0.1.0"),
        cache=cache,
    )

    hourly_weather = current_client.get_current_weather(point)
    if not hourly_weather:
        click.echo("Error: Failed to fetch current weather data.", err=True)
        sys.exit(1)

    # Get daily weather for today
    daily_weather_list = current_client.get_daily_weather(point)
    if not daily_weather_list:
        click.echo("Error: Failed to get daily weather data.", err=True)
        sys.exit(1)

    today_weather = daily_weather_list[0] if daily_weather_list else None
    if not today_weather:
        click.echo("Error: No weather data available for today.", err=True)
        sys.exit(1)

    # Check conditions
    conditions = analysis_engine.check_ideal_conditions(today_weather, hourly_weather)

    use_celsius = units.lower() in ("c", "both")
    print_alert(conditions, use_celsius)


@cli.command("monitor")
@click.option(
    "--location",
    "-l",
    type=str,
    default=None,
    help="Location (city/state, ZIP, or lat,lon). Uses config default if not specified.",
)
@click.option(
    "--interval",
    "-i",
    type=int,
    default=24,
    help="Check interval in hours (default: 24)",
)
@click.option(
    "--units",
    type=click.Choice(["F", "C", "both"], case_sensitive=False),
    default="F",
    help="Temperature units (default: F)",
)
@click.pass_context
def monitor(ctx: click.Context, location: Optional[str], interval: int, units: str) -> None:
    """Monitor weather conditions and alert when ideal conditions are detected."""
    config, cache = get_config_and_cache(ctx)
    point = get_location(location, config, cache)

    weather_config = config.get("weather", {})
    day_threshold = weather_config.get("day_threshold_f", 40.0)
    night_threshold = weather_config.get("night_threshold_f", 32.0)

    analysis_engine = AnalysisEngine(
        day_threshold_f=day_threshold,
        night_threshold_f=night_threshold,
    )

    current_client = CurrentWeatherClient(
        base_url=weather_config.get("api_base_url", "https://api.weather.gov"),
        user_agent=weather_config.get("user_agent", "SugarBushTool/0.1.0"),
        cache=cache,
    )

    click.echo(f"Monitoring weather for {point} (checking every {interval} hours)...")
    click.echo("Press Ctrl+C to stop monitoring\n")

    try:
        import time

        while True:
            click.echo(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Checking conditions...")

            hourly_weather = current_client.get_current_weather(point)
            if hourly_weather:
                daily_weather_list = current_client.get_daily_weather(point)
                if daily_weather_list:
                    today_weather = daily_weather_list[0]
                    conditions = analysis_engine.check_ideal_conditions(today_weather, hourly_weather)

                    use_celsius = units.lower() in ("c", "both")
                    print_status_summary(conditions, str(point), use_celsius)

                    if conditions.is_ideal:
                        print_alert(conditions, use_celsius)

            # Wait for next check
            time.sleep(interval * 3600)

    except KeyboardInterrupt:
        click.echo("\n\nMonitoring stopped.")


def main() -> None:
    """Main entry point for the CLI."""
    cli()


if __name__ == "__main__":
    main()
