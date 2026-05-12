"""Main pipeline orchestration."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from cal_wildfire_risk.config import ensure_dir, load_config, resolve_path
from cal_wildfire_risk.data import load_california_boundary, verify_data_sources
from cal_wildfire_risk.processing import (
    chunk_spatial,
    clip_dataarray_to_boundary,
    compute_all_climate_risks,
    compute_climate_risk,
    open_carbonplan_dataset,
    open_usda_raster,
    prepare_carbonplan_vars,
    reproject_match,
    verify_spatial_alignment,
    write_cog,
)
from cal_wildfire_risk.outputs import write_buildings_geoparquet

if TYPE_CHECKING:
    from cal_wildfire_risk.config import PipelineConfig

logger = logging.getLogger(__name__)


def validate_pipeline(config_path: Path | str) -> PipelineConfig:
    """
    Load configuration and validate all data sources.

    Parameters
    ----------
    config_path : Path or str
        Path to configuration YAML file

    Returns
    -------
    PipelineConfig
        Validated configuration

    Raises
    ------
    Exception
        If validation fails
    """
    config = load_config(config_path)
    logger.info(f"Loaded configuration from {config_path}")

    logger.info("Verifying data sources...")
    if not verify_data_sources(config, verbose=True):
        raise RuntimeError("One or more data sources are not accessible")

    logger.info("Data source validation complete")
    return config


def prepare_rasters(config: PipelineConfig) -> dict:
    """
    Prepare and materialize rasters as Cloud-Optimized GeoTIFFs.

    Parameters
    ----------
    config : PipelineConfig
        Pipeline configuration

    Returns
    -------
    dict
        Dictionary of output file paths
    """
    logger.info("Starting raster preparation...")

    # Setup
    nodata = config.processing.nodata_value
    target_crs = config.project.target_crs
    chunk_size = config.processing.spatial_chunk_size
    resampling = config.processing.resampling_method

    # Load boundary
    logger.info("Loading California boundary...")
    boundary = load_california_boundary(config).to_crs(target_crs)
    boundary_bounds = boundary.total_bounds

    # Load CarbonPlan dataset
    logger.info("Opening CarbonPlan Icechunk dataset...")
    cp_ds = open_carbonplan_dataset(config)
    cp_vars = config.data_sources.carbonplan.variables

    cp_subset = prepare_carbonplan_vars(
        cp_ds,
        [cp_vars["bp_2011"], cp_vars["bp_2011_riley"], cp_vars["crps_scott"]],
        target_crs,
    )
    cp_subset = chunk_spatial(cp_subset, chunk_size)

    # Extract variables
    logger.info("Extracting and clipping rasters...")
    bp_2011 = cp_subset[cp_vars["bp_2011"]]
    bp_2011 = clip_dataarray_to_boundary(bp_2011, boundary, boundary_bounds).astype(
        "float32"
    )

    bp_2011_riley = cp_subset[cp_vars["bp_2011_riley"]]
    bp_2011_riley = clip_dataarray_to_boundary(
        bp_2011_riley, boundary, boundary_bounds
    ).astype("float32")

    crps_scott = cp_subset[cp_vars["crps_scott"]]
    crps_scott = clip_dataarray_to_boundary(crps_scott, boundary, boundary_bounds).astype(
        "float32"
    )

    # Load USDA raster
    logger.info("Opening USDA raster...")
    usda_da = open_usda_raster(config.data_sources.usda.s3_uri)
    usda_da = chunk_spatial(usda_da, chunk_size)

    boundary_usda = boundary.to_crs(usda_da.rio.crs)
    usda_bounds = boundary_usda.total_bounds
    usda_da = clip_dataarray_to_boundary(usda_da, boundary_usda, usda_bounds)
    usda_da = reproject_match(usda_da, crps_scott, resampling)
    usda_da = clip_dataarray_to_boundary(usda_da, boundary, boundary_bounds).astype(
        "float32"
    )

    # Verify alignment
    logger.info("Verifying spatial alignment...")
    verify_spatial_alignment([bp_2011, bp_2011_riley, usda_da, crps_scott])

    # Compute climate risk rasters
    logger.info("Computing climate risk rasters...")
    risk_bp_2011 = compute_climate_risk(bp_2011, crps_scott, name="risk_bp_2011")
    risk_bp_2011_riley = compute_climate_risk(
        bp_2011_riley, crps_scott, name="risk_bp_2011_riley"
    )
    risk_usda = compute_climate_risk(usda_da, crps_scott, name="risk_bp_usda")

    # Write outputs
    logger.info("Writing COG outputs...")
    outputs_config = config.outputs
    rasters_dir = resolve_path(
        Path.cwd(), outputs_config.rasters.directory
    )  # Simplified path resolution

    output_files = {}

    write_cog(bp_2011, rasters_dir / "bp_2011_ca.tif", nodata)
    output_files["bp_2011"] = str(rasters_dir / "bp_2011_ca.tif")

    write_cog(bp_2011_riley, rasters_dir / "bp_2011_riley_ca.tif", nodata)
    output_files["bp_2011_riley"] = str(rasters_dir / "bp_2011_riley_ca.tif")

    write_cog(usda_da, rasters_dir / "bp_usda_ca.tif", nodata)
    output_files["bp_usda"] = str(rasters_dir / "bp_usda_ca.tif")

    write_cog(crps_scott, rasters_dir / "crps_scott_ca.tif", nodata)
    output_files["crps_scott"] = str(rasters_dir / "crps_scott_ca.tif")

    write_cog(risk_bp_2011, rasters_dir / "risk_bp_2011_ca.tif", nodata)
    output_files["risk_bp_2011"] = str(rasters_dir / "risk_bp_2011_ca.tif")

    write_cog(risk_bp_2011_riley, rasters_dir / "risk_bp_2011_riley_ca.tif", nodata)
    output_files["risk_bp_2011_riley"] = str(rasters_dir / "risk_bp_2011_riley_ca.tif")

    write_cog(risk_usda, rasters_dir / "risk_bp_usda_ca.tif", nodata)
    output_files["risk_bp_usda"] = str(rasters_dir / "risk_bp_usda_ca.tif")

    logger.info(f"Raster preparation complete. Output: {rasters_dir}")
    return output_files


def build_buildings(config: PipelineConfig) -> None:
    """
    Build buildings dataset by sampling rasters.

    Parameters
    ----------
    config : PipelineConfig
        Pipeline configuration
    """
    logger.info("Starting buildings dataset creation...")
    logger.info("This is a placeholder - implement building sampling logic")
    # This will be implemented with the actual building sampling from the existing code
