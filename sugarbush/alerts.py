"""Alert generation for ideal sugaring conditions."""

from datetime import date, datetime
from typing import Optional

import click
from rich.console import Console
from rich.table import Table

from sugarbush.weather.models import IdealConditions

# Unicode symbols for better visual output
CHECK_MARK = "✓"
CROSS_MARK = "✗"
TEMP_SYMBOL = "°"


def format_alert(conditions: IdealConditions, use_celsius: bool = False) -> str:
    """
    Format an alert message for ideal conditions.

    Parameters
    ----------
    conditions : IdealConditions
        Ideal conditions data.
    use_celsius : bool
        Whether to display temperatures in Celsius.

    Returns
    -------
    str
        Formatted alert message.
    """
    if use_celsius:
        day_temp = f"{conditions.day_temp_c:.1f}°C"
        night_temp = f"{conditions.night_temp_c:.1f}°C"
        day_threshold = f"{conditions.day_threshold_c:.1f}°C"
        night_threshold = f"{conditions.night_threshold_c:.1f}°C"
    else:
        day_temp = f"{conditions.day_temp_f:.1f}°F"
        night_temp = f"{conditions.night_temp_f:.1f}°F"
        day_threshold = f"{conditions.day_threshold_f:.1f}°F"
        night_threshold = f"{conditions.night_threshold_f:.1f}°F"

    status = "IDEAL CONDITIONS" if conditions.is_ideal else "NOT IDEAL"
    status_symbol = CHECK_MARK if conditions.is_ideal else CROSS_MARK

    day_status = CHECK_MARK if conditions.day_ideal else CROSS_MARK
    night_status = CHECK_MARK if conditions.night_ideal else CROSS_MARK

    message = f"""
{'=' * 60}
{status_symbol} {status} - {conditions.date}
{'=' * 60}
Day Temperature:   {day_temp:>8} (threshold: >{day_threshold}) {day_status}
Night Temperature: {night_temp:>8} (threshold: <{night_threshold}) {night_status}
{'=' * 60}
"""
    return message


def print_alert(conditions: IdealConditions, use_celsius: bool = False) -> None:
    """
    Print an alert to console.

    Parameters
    ----------
    conditions : IdealConditions
        Ideal conditions data.
    use_celsius : bool
        Whether to display temperatures in Celsius.
    """
    message = format_alert(conditions, use_celsius)
    if conditions.is_ideal:
        click.echo(click.style(message, fg="green", bold=True))
    else:
        click.echo(click.style(message, fg="yellow"))


def print_status_summary(
    conditions: IdealConditions,
    location_name: Optional[str] = None,
    use_celsius: bool = False,
) -> None:
    """
    Print a status summary for current conditions.

    Parameters
    ----------
    conditions : IdealConditions
        Ideal conditions data.
    location_name : str, optional
        Name of the location.
    use_celsius : bool
        Whether to display temperatures in Celsius.
    """
    if location_name:
        click.echo(f"\nLocation: {location_name}")

    if use_celsius:
        day_temp = f"{conditions.day_temp_c:.1f}°C"
        night_temp = f"{conditions.night_temp_c:.1f}°C"
    else:
        day_temp = f"{conditions.day_temp_f:.1f}°F"
        night_temp = f"{conditions.night_temp_f:.1f}°F"

    status = "IDEAL" if conditions.is_ideal else "NOT IDEAL"
    color = "green" if conditions.is_ideal else "yellow"

    click.echo(f"Date: {conditions.date}")
    click.echo(f"Status: {click.style(status, fg=color, bold=True)}")
    click.echo(f"Day: {day_temp} ({CHECK_MARK if conditions.day_ideal else CROSS_MARK})")
    click.echo(f"Night: {night_temp} ({CHECK_MARK if conditions.night_ideal else CROSS_MARK})")


def print_analysis_results(analysis: dict, use_celsius: bool = False) -> None:
    """
    Print historical analysis results.

    Parameters
    ----------
    analysis : dict
        Analysis results from analyze_historical() or analyze_multiple_years().
    use_celsius : bool
        Whether to display temperatures in Celsius.
    """
    if "yearly_analyses" in analysis:
        # Multi-year analysis
        click.echo("\n" + "=" * 60)
        click.echo("HISTORICAL ANALYSIS - MULTIPLE YEARS")
        click.echo("=" * 60)
        click.echo(f"Years Analyzed: {analysis['years_analyzed']}")
        click.echo(
            f"Years with Ideal Conditions: {analysis['years_with_ideal_conditions']}"
        )
        click.echo(f"Frequency: {analysis['frequency']:.1%}")

        if analysis.get("average_start_date"):
            click.echo(f"Average Start Date: {analysis['average_start_date'].strftime('%B %d')}")
        click.echo(
            f"Average Duration: {analysis['average_duration_days']:.1f} days"
        )

        click.echo("\nYear-by-Year Breakdown:")
        click.echo("-" * 60)
        for year, year_analysis in analysis["yearly_analyses"].items():
            click.echo(f"\n{year}:")
            if year_analysis["total_ideal_days"] > 0:
                click.echo(
                    f"  Ideal Days: {year_analysis['total_ideal_days']}"
                )
                click.echo(
                    f"  First Ideal Date: {year_analysis['first_ideal_date']}"
                )
                click.echo(
                    f"  Last Ideal Date: {year_analysis['last_ideal_date']}"
                )
                click.echo(f"  Ideal Ranges: {len(year_analysis['ideal_ranges'])}")
                for i, range_data in enumerate(year_analysis["ideal_ranges"], 1):
                    click.echo(
                        f"    {i}. {range_data['start']} to {range_data['end']} "
                        f"({range_data['duration_days']} days)"
                    )
            else:
                click.echo("  No ideal conditions found")
    else:
        # Single year analysis
        click.echo("\n" + "=" * 60)
        click.echo(f"HISTORICAL ANALYSIS - {analysis.get('year', 'Unknown Year')}")
        click.echo("=" * 60)
        click.echo(f"Total Ideal Days: {analysis['total_ideal_days']}")

        if analysis.get("first_ideal_date"):
            click.echo(f"First Ideal Date: {analysis['first_ideal_date']}")
        if analysis.get("last_ideal_date"):
            click.echo(f"Last Ideal Date: {analysis['last_ideal_date']}")

        if analysis.get("average_start_date"):
            click.echo(f"Average Start Date: {analysis['average_start_date'].strftime('%B %d')}")
        click.echo(f"Average Duration: {analysis['average_duration']:.1f} days")

        click.echo(f"\nIdeal Ranges: {len(analysis['ideal_ranges'])}")
        for i, range_data in enumerate(analysis["ideal_ranges"], 1):
            click.echo(
                f"  {i}. {range_data['start']} to {range_data['end']} "
                f"({range_data['duration_days']} days)"
            )


def print_forecast(forecast: dict, use_celsius: bool = False) -> None:
    """
    Print forecast information.

    Parameters
    ----------
    forecast : dict
        Forecast results from forecast_current_year().
    use_celsius : bool
        Whether to display temperatures in Celsius.
    """
    click.echo("\n" + "=" * 60)
    click.echo("FORECAST FOR CURRENT YEAR")
    click.echo("=" * 60)

    if not forecast.get("forecast_available"):
        click.echo(forecast.get("message", "Forecast not available"))
        return

    click.echo(
        f"Estimated Start Date: {forecast['estimated_start_date'].strftime('%B %d, %Y')}"
    )
    click.echo(
        f"Estimated End Date: {forecast['estimated_end_date'].strftime('%B %d, %Y')}"
    )
    click.echo(f"Estimated Duration: {forecast['estimated_duration_days']} days")

    if forecast.get("is_current_period"):
        click.echo(click.style("\n✓ Currently in ideal sugaring period!", fg="green", bold=True))
    elif forecast.get("is_past_period"):
        click.echo(click.style("\n✗ Ideal sugaring period has passed", fg="yellow"))
    elif forecast.get("days_until_start") is not None:
        days = forecast["days_until_start"]
        click.echo(f"\n{days} days until estimated start of ideal period")


def print_ideal_dates_table(analysis: dict, use_celsius: bool = False) -> None:
    """
    Print ideal sugarbushing dates for each year in a formatted table.

    Parameters
    ----------
    analysis : dict
        Analysis results from analyze_multiple_years().
    use_celsius : bool
        Whether to display temperatures in Celsius (not used in table, kept for consistency).
    """
    if "yearly_analyses" not in analysis:
        # Single year analysis - use existing function
        print_analysis_results(analysis, use_celsius)
        return

    console = Console()

    # Display summary statistics
    console.print("\n[bold]HISTORICAL ANALYSIS - MULTIPLE YEARS[/bold]")
    console.print(f"Years Analyzed: {analysis['years_analyzed']}")
    console.print(f"Years with Ideal Conditions: {analysis['years_with_ideal_conditions']}")
    console.print(f"Frequency: {analysis['frequency']:.1%}")

    if analysis.get("average_start_date"):
        console.print(
            f"Average Start Date: {analysis['average_start_date'].strftime('%B %d')}"
        )
    console.print(f"Average Duration: {analysis['average_duration_days']:.1f} days")

    # Create table
    table = Table(title="Ideal Sugarbushing Dates by Year", show_header=True, header_style="bold magenta")
    table.add_column("Year", style="cyan", justify="right")
    table.add_column("Start Date", style="green")
    table.add_column("End Date", style="green")
    table.add_column("Duration", style="yellow", justify="right")
    table.add_column("Total Ideal Days", style="blue", justify="right")

    # Sort years descending (most recent first)
    sorted_years = sorted(analysis["yearly_analyses"].keys(), reverse=True)

    for year in sorted_years:
        year_analysis = analysis["yearly_analyses"][year]

        if year_analysis["total_ideal_days"] > 0:
            # Format dates
            start_date_str = (
                year_analysis["first_ideal_date"].strftime("%b %d")
                if year_analysis.get("first_ideal_date")
                else "N/A"
            )
            end_date_str = (
                year_analysis["last_ideal_date"].strftime("%b %d")
                if year_analysis.get("last_ideal_date")
                else "N/A"
            )

            # Calculate duration (days between first and last ideal date)
            if year_analysis.get("first_ideal_date") and year_analysis.get("last_ideal_date"):
                duration_days = (
                    year_analysis["last_ideal_date"] - year_analysis["first_ideal_date"]
                ).days + 1
                duration_str = f"{duration_days} days"
            else:
                duration_str = "N/A"

            table.add_row(
                str(year),
                start_date_str,
                end_date_str,
                duration_str,
                str(year_analysis["total_ideal_days"]),
            )
        else:
            # Show "No ideal conditions" message
            table.add_row(
                str(year),
                "[dim]No ideal conditions[/dim]",
                "[dim]found[/dim]",
                "0 days",
                "0",
            )

    console.print("\n")
    console.print(table)
