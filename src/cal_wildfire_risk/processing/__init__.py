"""Processing package initialization."""

from .alignment import SpatialAlignmentError, check_spatial_alignment, verify_spatial_alignment
from .climate_risk import compute_all_climate_risks, compute_climate_risk
from .rasters import (
    chunk_spatial,
    clip_dataarray_to_boundary,
    open_carbonplan_dataset,
    open_usda_raster,
    prepare_carbonplan_vars,
    reproject_match,
    write_cog,
)

__all__ = [
    "compute_climate_risk",
    "compute_all_climate_risks",
    "verify_spatial_alignment",
    "check_spatial_alignment",
    "SpatialAlignmentError",
    "open_carbonplan_dataset",
    "open_usda_raster",
    "prepare_carbonplan_vars",
    "chunk_spatial",
    "clip_dataarray_to_boundary",
    "reproject_match",
    "write_cog",
]
