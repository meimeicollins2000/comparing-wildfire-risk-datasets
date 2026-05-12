"""Command-line interface."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import click

from cal_wildfire_risk.config import load_config
from cal_wildfire_risk.pipeline import build_buildings, prepare_rasters, validate_pipeline


def setup_logging(verbose: bool = False) -> None:
    """Setup logging configuration."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


@click.group()
@click.option("-v", "--verbose", is_flag=True, help="Enable verbose logging")
@click.pass_context
def cli(ctx: click.Context, verbose: bool) -> None:
    """California Wildfire Climate Risk Comparison Pipeline."""
    setup_logging(verbose)
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose


@cli.command()
@click.option(
    "--config",
    type=click.Path(exists=True),
    default="config/defaults.yaml",
    help="Path to configuration file",
)
@click.pass_context
def validate(ctx: click.Context, config: str) -> None:
    """Validate configuration and data sources."""
    click.echo(f"Validating configuration: {config}")
    try:
        validate_pipeline(Path(config))
        click.echo("✓ Configuration valid")
        click.echo("✓ All data sources accessible")
    except Exception as e:
        click.echo(f"✗ Validation failed: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option(
    "--config",
    type=click.Path(exists=True),
    default="config/defaults.yaml",
    help="Path to configuration file",
)
@click.pass_context
def prepare_rasters_cmd(ctx: click.Context, config: str) -> None:
    """Prepare and materialize rasters as Cloud-Optimized GeoTIFFs."""
    click.echo(f"Preparing rasters with config: {config}")
    try:
        config_obj = load_config(Path(config))
        outputs = prepare_rasters(config_obj)
        click.echo("✓ Raster preparation complete")
        for name, path in outputs.items():
            click.echo(f"  {name}: {path}")
    except Exception as e:
        click.echo(f"✗ Raster preparation failed: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option(
    "--config",
    type=click.Path(exists=True),
    default="config/defaults.yaml",
    help="Path to configuration file",
)
@click.pass_context
def build_buildings_cmd(ctx: click.Context, config: str) -> None:
    """Build buildings dataset by sampling rasters at building centroids."""
    click.echo(f"Building buildings dataset with config: {config}")
    try:
        config_obj = load_config(Path(config))
        build_buildings(config_obj)
        click.echo("✓ Buildings dataset creation complete")
    except Exception as e:
        click.echo(f"✗ Buildings dataset creation failed: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option(
    "--config",
    type=click.Path(exists=True),
    default="config/defaults.yaml",
    help="Path to configuration file",
)
@click.option(
    "--skip-validation",
    is_flag=True,
    default=False,
    help="Skip data source accessibility checks and proceed directly to processing",
)
@click.pass_context
def run(ctx: click.Context, config: str, skip_validation: bool) -> None:
    """Run full pipeline: validate, prepare rasters, build buildings."""
    click.echo(f"Running full pipeline with config: {config}")
    try:
        if skip_validation:
            config_obj = load_config(Path(config))
        else:
            config_obj = validate_pipeline(Path(config))
        prepare_rasters(config_obj)
        build_buildings(config_obj)
        click.echo("✓ Full pipeline complete")
    except Exception as e:
        click.echo(f"✗ Pipeline failed: {e}", err=True)
        sys.exit(1)


def main() -> None:
    """Main entry point."""
    cli(obj={})


if __name__ == "__main__":
    main()
