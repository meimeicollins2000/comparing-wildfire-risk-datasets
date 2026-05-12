"""Climate risk computation."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import xarray as xr

if TYPE_CHECKING:
    from cal_wildfire_risk.config import PipelineConfig


def compute_climate_risk(
    burn_probability: xr.DataArray,
    crps: xr.DataArray,
    name: str = "climate_risk",
) -> xr.DataArray:
    """
    Compute climate risk as burn probability × conditional risk to structures.

    Parameters
    ----------
    burn_probability : DataArray
        Burn probability raster (0-1)
    crps : DataArray
        Conditional risk to potential structures (0-1 scale)
    name : str
        Name for output data variable

    Returns
    -------
    DataArray
        Climate risk raster (computed as BP × CRPS)

    Notes
    -----
    Formula: climate_risk = burn_probability × crps

    Both inputs must have compatible spatial dimensions and coordinates.
    """
    risk = burn_probability * crps
    risk.name = name
    return risk


def compute_all_climate_risks(
    burn_probability_rasters: dict[str, xr.DataArray],
    crps: xr.DataArray,
) -> dict[str, xr.DataArray]:
    """
    Compute climate risk for all burn probability datasets.

    Parameters
    ----------
    burn_probability_rasters : dict[str, DataArray]
        Dictionary of burn probability rasters, keyed by dataset name
        (e.g., {"bp_2011": DataArray, "bp_2011_riley": DataArray, ...})
    crps : DataArray
        Conditional risk to potential structures

    Returns
    -------
    dict[str, DataArray]
        Dictionary of computed climate risk rasters, with names like
        "risk_bp_2011", "risk_bp_2011_riley", etc.

    Examples
    --------
    >>> bp_rasters = {
    ...     "bp_2011": da1,
    ...     "bp_2011_riley": da2,
    ...     "bp_usda": da3,
    ... }
    >>> risk_rasters = compute_all_climate_risks(bp_rasters, crps)
    >>> risk_rasters.keys()
    dict_keys(['risk_bp_2011', 'risk_bp_2011_riley', 'risk_bp_usda'])
    """
    risk_rasters = {}
    for bp_name, bp_da in burn_probability_rasters.items():
        risk_name = f"risk_{bp_name}"
        risk_rasters[risk_name] = compute_climate_risk(bp_da, crps, name=risk_name)

    return risk_rasters
