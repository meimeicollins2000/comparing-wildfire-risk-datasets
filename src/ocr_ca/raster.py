from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from typing import Any, Dict, Iterable

import icechunk
import numpy as np
import rioxarray as rxr
import xarray as xr
from rasterio.enums import Resampling


def open_carbonplan_dataset(config: Dict[str, Any]) -> xr.Dataset:
    cp = config["data"]["carbonplan"]
    storage = icechunk.s3_storage(
        bucket=cp["s3_bucket"],
        prefix=cp["s3_prefix"],
        region="us-west-2",
        anonymous=True,
    )
    repo = icechunk.Repository.open(storage)
    session = repo.readonly_session("main")
    return xr.open_dataset(session.store, engine="zarr", chunks="auto")


def prepare_carbonplan_vars(
    dataset: xr.Dataset,
    variables: Iterable[str],
    target_crs: str,
) -> xr.Dataset:
    subset = dataset[list(variables)]
    if "longitude" in subset.dims and "latitude" in subset.dims:
        subset = subset.rio.set_spatial_dims(
            x_dim="longitude", y_dim="latitude", inplace=False
        )
    elif "x" in subset.dims and "y" in subset.dims:
        subset = subset.rio.set_spatial_dims(x_dim="x", y_dim="y", inplace=False)
    else:
        raise ValueError("Unable to determine spatial dimensions for CarbonPlan dataset.")
    subset = subset.rio.write_crs(target_crs, inplace=False)
    return subset


def chunk_spatial(
    data: xr.Dataset | xr.DataArray,
    chunk_size: int | None,
) -> xr.Dataset | xr.DataArray:
    if not chunk_size or importlib.util.find_spec("dask") is None:
        return data
    dims = {dim: chunk_size for dim in data.dims if dim in {"longitude", "latitude", "x", "y"}}
    if not dims:
        return data
    return data.chunk(dims)


def _as_rasterio_path(path_or_uri: str | Path) -> str:
    path_str = str(path_or_uri)
    if path_str.startswith("s3://"):
        _, _, remainder = path_str.partition("s3://")
        bucket, _, key = remainder.partition("/")
        if not bucket or not key:
            raise ValueError(f"Invalid s3 URI: {path_str}")
        return f"/vsis3/{bucket}/{key}"
    return path_str


def open_usda_raster(path_or_uri: str | Path) -> xr.DataArray:
    # Public Source Cooperative objects should be read anonymously.
    os.environ.setdefault("AWS_NO_SIGN_REQUEST", "YES")
    os.environ.setdefault("AWS_REGION", "us-west-2")
    rasterio_path = _as_rasterio_path(path_or_uri)
    da = rxr.open_rasterio(rasterio_path, masked=True, chunks="auto").squeeze()
    if da.rio.crs is None:
        raise ValueError("USDA raster is missing CRS information.")
    return da


def clip_dataset_to_boundary(
    dataset: xr.Dataset,
    boundary_gdf,
) -> xr.Dataset:
    clipped = xr.Dataset()
    for name in dataset.data_vars:
        clipped[name] = dataset[name].rio.clip(
            boundary_gdf.geometry,
            boundary_gdf.crs,
            drop=True,
        )
    return clipped


def clip_dataarray_to_boundary(
    dataarray: xr.DataArray,
    boundary_gdf,
    bounds: tuple[float, float, float, float] | None = None,
) -> xr.DataArray:
    if bounds is not None:
        minx, miny, maxx, maxy = bounds
        dataarray = dataarray.rio.clip_box(minx=minx, miny=miny, maxx=maxx, maxy=maxy)
    return dataarray.rio.clip(boundary_gdf.geometry, boundary_gdf.crs, drop=True)


def reproject_match(
    dataarray: xr.DataArray,
    match: xr.DataArray,
    resampling: str,
) -> xr.DataArray:
    resampling_enum = Resampling[resampling.lower()]
    return dataarray.rio.reproject_match(match, resampling=resampling_enum)


def compute_risk(
    burn_probability: xr.DataArray,
    crps: xr.DataArray,
    nodata: float,
) -> xr.DataArray:
    risk = (burn_probability * crps).where(
        ~np.isnan(burn_probability) & ~np.isnan(crps)
    )
    risk = risk.astype("float32")
    risk = risk.rio.write_nodata(nodata, inplace=False)
    return risk


def write_cog(
    dataarray: xr.DataArray,
    output_path: Path,
    nodata: float,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    dataarray = dataarray.astype("float32")
    dataarray = dataarray.rio.write_nodata(nodata, inplace=False)
    dataarray.rio.to_raster(
        output_path,
        driver="COG",
        compress="DEFLATE",
        overview_resampling="nearest",
    )
