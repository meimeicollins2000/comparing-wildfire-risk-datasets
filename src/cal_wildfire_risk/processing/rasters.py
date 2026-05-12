"""Raster data operations."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from typing import TYPE_CHECKING, Optional

import numpy as np
import rioxarray as rxr
import xarray as xr
from rasterio.enums import Resampling

if TYPE_CHECKING:
    from cal_wildfire_risk.config import PipelineConfig


def open_carbonplan_dataset(config: PipelineConfig) -> xr.Dataset:
    """
    Open CarbonPlan Icechunk/Zarr dataset.

    Parameters
    ----------
    config : PipelineConfig
        Pipeline configuration

    Returns
    -------
    Dataset
        xarray Dataset with all CarbonPlan variables
    """
    import icechunk

    cp = config.data_sources.carbonplan
    storage = icechunk.s3_storage(
        bucket=cp.bucket,
        prefix=cp.prefix,
        region=cp.region,
        anonymous=cp.anonymous,
    )
    repo = icechunk.Repository.open(storage)
    session = repo.readonly_session("main")
    return xr.open_dataset(session.store, engine="zarr", chunks="auto")


def prepare_carbonplan_vars(
    dataset: xr.Dataset,
    variables: list[str],
    target_crs: str,
) -> xr.Dataset:
    """
    Prepare CarbonPlan variables with spatial metadata.

    Parameters
    ----------
    dataset : Dataset
        CarbonPlan dataset
    variables : list[str]
        Variable names to extract
    target_crs : str
        Target coordinate reference system (e.g., "EPSG:4326")

    Returns
    -------
    Dataset
        Subset with spatial dimensions and CRS set
    """
    subset = dataset[variables]

    # Identify spatial dimensions
    if "longitude" in subset.dims and "latitude" in subset.dims:
        subset = subset.rio.set_spatial_dims(
            x_dim="longitude", y_dim="latitude", inplace=False
        )
    elif "x" in subset.dims and "y" in subset.dims:
        subset = subset.rio.set_spatial_dims(x_dim="x", y_dim="y", inplace=False)
    else:
        raise ValueError("Unable to determine spatial dimensions for CarbonPlan dataset")

    subset = subset.rio.write_crs(target_crs, inplace=False)
    return subset


def open_usda_raster(s3_uri: str) -> xr.DataArray:
    """
    Open USDA burn probability COG.

    Parameters
    ----------
    s3_uri : str
        S3 URI to USDA COG (e.g., "s3://bucket/path/file.tif")

    Returns
    -------
    DataArray
        USDA raster data with spatial metadata
    """
    os.environ.setdefault("AWS_NO_SIGN_REQUEST", "YES")
    os.environ.setdefault("AWS_REGION", "us-west-2")

    # Convert S3 URI to GDAL /vsis3 path
    if s3_uri.startswith("s3://"):
        _, _, remainder = s3_uri.partition("s3://")
        bucket, _, key = remainder.partition("/")
        rasterio_path = f"/vsis3/{bucket}/{key}"
    else:
        rasterio_path = str(s3_uri)

    da = rxr.open_rasterio(rasterio_path, masked=True, chunks="auto").squeeze()

    if da.rio.crs is None:
        raise ValueError("USDA raster is missing CRS information")

    return da


def chunk_spatial(
    data: xr.Dataset | xr.DataArray,
    chunk_size: Optional[int] = None,
) -> xr.Dataset | xr.DataArray:
    """
    Apply spatial chunking for dask computation.

    Parameters
    ----------
    data : Dataset or DataArray
        Input data to chunk
    chunk_size : int, optional
        Chunk size in pixels. If None or if dask not available, returns unchanged.

    Returns
    -------
    Dataset or DataArray
        Chunked data
    """
    if not chunk_size or importlib.util.find_spec("dask") is None:
        return data

    spatial_dims = {"longitude", "latitude", "x", "y"}
    dims = {dim: chunk_size for dim in data.dims if dim in spatial_dims}

    if not dims:
        return data

    return data.chunk(dims)


def clip_dataarray_to_boundary(
    da: xr.DataArray,
    boundary_gdf,
    boundary_bounds: np.ndarray,
) -> xr.DataArray:
    """
    Clip raster to boundary extent.

    Parameters
    ----------
    da : DataArray
        Input raster
    boundary_gdf : GeoDataFrame
        Boundary geometry
    boundary_bounds : array
        Bounds [minx, miny, maxx, maxy]

    Returns
    -------
    DataArray
        Clipped raster
    """
    return da.rio.clip_box(*boundary_bounds)


def reproject_match(
    source: xr.DataArray,
    template: xr.DataArray,
    resampling: str = "bilinear",
) -> xr.DataArray:
    """
    Reproject source raster to match template.

    Parameters
    ----------
    source : DataArray
        Source raster to reproject
    template : DataArray
        Template raster to match
    resampling : str
        Resampling method ("bilinear", "nearest", etc.)

    Returns
    -------
    DataArray
        Reprojected raster
    """
    return source.rio.reproject_match(template, resampling=resampling)


def write_cog(
    da: xr.DataArray,
    output_path: Path | str,
    nodata: Optional[float] = None,
) -> None:
    """
    Write raster as Cloud-Optimized GeoTIFF.

    Parameters
    ----------
    da : DataArray
        Input raster
    output_path : Path or str
        Output file path
    nodata : float, optional
        No-data value
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if nodata is not None:
        da = da.rio.write_nodata(nodata)

    da.rio.to_raster(
        output_path,
        driver="COG",
        COMPRESS="DEFLATE",
        TILED=True,
        BLOCKXSIZE=512,
        BLOCKYSIZE=512,
    )
