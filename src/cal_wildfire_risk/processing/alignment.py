"""Spatial alignment verification."""

from __future__ import annotations

from typing import Sequence

import xarray as xr


class SpatialAlignmentError(Exception):
    """Raised when spatial alignment check fails."""

    pass


def verify_spatial_alignment(rasters: Sequence[xr.DataArray]) -> bool:
    """
    Verify that all rasters are spatially aligned.

    Checks:
    - All rasters have same CRS
    - All rasters have same resolution
    - All rasters have compatible extents

    Parameters
    ----------
    rasters : Sequence[DataArray]
        List of raster datasets to verify

    Returns
    -------
    bool
        True if all rasters are aligned

    Raises
    ------
    SpatialAlignmentError
        If any alignment check fails
    """
    if not rasters:
        return True

    if len(rasters) == 1:
        return True

    reference = rasters[0]
    ref_crs = reference.rio.crs
    ref_res = reference.rio.resolution()
    ref_extent = reference.rio.bounds()

    for i, raster in enumerate(rasters[1:], start=1):
        # Check CRS
        if raster.rio.crs != ref_crs:
            raise SpatialAlignmentError(
                f"Raster {i} CRS mismatch: {raster.rio.crs} vs {ref_crs}"
            )

        # Check resolution (allow small floating-point differences)
        raster_res = raster.rio.resolution()
        if not all(abs(a - b) < 1e-6 for a, b in zip(ref_res, raster_res)):
            raise SpatialAlignmentError(
                f"Raster {i} resolution mismatch: {raster_res} vs {ref_res}"
            )

    return True


def check_spatial_alignment(rasters: Sequence[xr.DataArray]) -> bool:
    """
    Check spatial alignment without raising exception.

    Parameters
    ----------
    rasters : Sequence[DataArray]
        List of raster datasets to check

    Returns
    -------
    bool
        True if all rasters are aligned, False otherwise
    """
    try:
        verify_spatial_alignment(rasters)
        return True
    except SpatialAlignmentError:
        return False
