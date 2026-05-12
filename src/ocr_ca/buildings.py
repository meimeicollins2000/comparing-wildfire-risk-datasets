from __future__ import annotations

import os
import warnings
from pathlib import Path
from typing import Any, Dict, List

import geopandas as gpd
import numpy as np
import pyarrow.parquet as pq
import rasterio
from rasterio.warp import transform
import s3fs
import xarray as xr
from tqdm import tqdm

from ocr_ca.raster import open_carbonplan_dataset, prepare_carbonplan_vars

warnings.filterwarnings("ignore", message="Geometry is in a geographic CRS")


def list_county_partitions(s3_uri: str, state_fips: str) -> List[str]:
    if not s3_uri.startswith("s3://"):
        raise ValueError("Buildings dataset must be an s3:// URI.")
    _, _, remainder = s3_uri.partition("s3://")
    bucket, _, key_prefix = remainder.partition("/")
    key_prefix = key_prefix.rstrip("/")
    base_prefix = f"{bucket}/{key_prefix}/state_fips={state_fips}"

    fs = s3fs.S3FileSystem(anon=True, client_kwargs={"region_name": "us-west-2"})
    items = fs.ls(base_prefix, detail=False)
    counties: List[str] = []
    for item in items:
        name = item.split("/")[-1]
        if name.startswith("county_fips="):
            counties.append(name.split("=", 1)[1])
    return sorted(counties)


def _as_rasterio_path(path_or_uri: str | Path) -> str:
    path_str = str(path_or_uri)
    if path_str.startswith("s3://"):
        _, _, remainder = path_str.partition("s3://")
        bucket, _, key = remainder.partition("/")
        if not bucket or not key:
            raise ValueError(f"Invalid s3 URI: {path_str}")
        return f"/vsis3/{bucket}/{key}"
    return path_str


def _sample_carbonplan_values(
    cp_subset: xr.Dataset,
    xs: np.ndarray,
    ys: np.ndarray,
    var_names: Dict[str, str],
) -> Dict[str, np.ndarray]:
    """Sample CarbonPlan data at points without loading entire dataset into memory."""
    x_dim = cp_subset.rio.x_dim
    y_dim = cp_subset.rio.y_dim
    x_coords = np.asarray(cp_subset[x_dim].values)
    y_coords = np.asarray(cp_subset[y_dim].values)

    def nearest_indices(coords: np.ndarray, values: np.ndarray) -> np.ndarray:
        asc = coords[0] <= coords[-1]
        if asc:
            idx = np.searchsorted(coords, values)
            idx = np.clip(idx, 1, len(coords) - 1)
            left = coords[idx - 1]
            right = coords[idx]
            return np.where(np.abs(values - left) <= np.abs(right - values), idx - 1, idx)
        rev = coords[::-1]
        idx_rev = np.searchsorted(rev, values)
        idx_rev = np.clip(idx_rev, 1, len(rev) - 1)
        left = rev[idx_rev - 1]
        right = rev[idx_rev]
        nearest_rev = np.where(
            np.abs(values - left) <= np.abs(right - values),
            idx_rev - 1,
            idx_rev,
        )
        return (len(coords) - 1 - nearest_rev).astype(np.int64)

    x_idx = nearest_indices(x_coords, xs)
    y_idx = nearest_indices(y_coords, ys)
    x_indexer = xr.DataArray(x_idx, dims="points")
    y_indexer = xr.DataArray(y_idx, dims="points")

    return {
        "bp_2011": cp_subset[var_names["bp_2011"]]
        .isel({y_dim: y_indexer, x_dim: x_indexer})
        .to_numpy()
        .astype("float32"),
        "bp_2011_riley": cp_subset[var_names["bp_2011_riley"]]
        .isel({y_dim: y_indexer, x_dim: x_indexer})
        .to_numpy()
        .astype("float32"),
        "crps_scott": cp_subset[var_names["crps_scott"]]
        .isel({y_dim: y_indexer, x_dim: x_indexer})
        .to_numpy()
        .astype("float32"),
    }


def _sample_usda_values(
    src,
    xs: np.ndarray,
    ys: np.ndarray,
    source_crs: str,
) -> np.ndarray:
    tx_xs, tx_ys = transform(source_crs, src.crs, xs.tolist(), ys.tolist())
    values = np.array([val[0] for val in src.sample(zip(tx_xs, tx_ys))], dtype="float32")
    if src.nodata is not None:
        values = np.where(values == src.nodata, np.nan, values)
    return values


def build_buildings_dataset(
    s3_uri: str,
    output_dir: Path,
    state_fips: str,
    carbonplan_config: Dict[str, Any],
    carbonplan_variables: Dict[str, str],
    usda_s3_uri: str,
    target_crs: str,
    keep_columns: List[str] | None = None,
    batch_size: int | None = None,
) -> None:
    counties = list_county_partitions(s3_uri, state_fips)
    storage_options = {"anon": True, "client_kwargs": {"region_name": "us-west-2"}}
    _, _, remainder = s3_uri.partition("s3://")
    bucket, _, key_prefix = remainder.partition("/")
    key_prefix = key_prefix.rstrip("/")
    fs = s3fs.S3FileSystem(anon=True, client_kwargs={"region_name": "us-west-2"})

    cp_ds = open_carbonplan_dataset({"data": {"carbonplan": carbonplan_config}})
    cp_subset = prepare_carbonplan_vars(
        cp_ds,
        [
            carbonplan_variables["bp_2011"],
            carbonplan_variables["bp_2011_riley"],
            carbonplan_variables["crps_scott"],
        ],
        target_crs,
    )

    os.environ.setdefault("AWS_NO_SIGN_REQUEST", "YES")
    os.environ.setdefault("AWS_REGION", "us-west-2")
    usda_src = rasterio.open(_as_rasterio_path(usda_s3_uri))

    try:
        for county in tqdm(counties, desc="Processing counties"):
            county_prefix = f"{bucket}/{key_prefix}/state_fips={state_fips}/county_fips={county}"
            files = sorted(fs.glob(f"{county_prefix}/*.parquet"))
            if not files:
                continue

            county_dir = output_dir / f"state_fips={state_fips}" / f"county_fips={county}"
            county_dir.mkdir(parents=True, exist_ok=True)
            part_idx = 0

            for file_path in files:
                columns = None
                if keep_columns:
                    with fs.open(file_path, "rb") as handle:
                        schema = pq.read_schema(handle)
                    available = set(schema.names)
                    columns = [col for col in keep_columns if col in available] + ["geometry"]
                gdf = gpd.read_parquet(
                    f"s3://{file_path}",
                    storage_options=storage_options,
                    columns=columns,
                )

                if gdf.crs is None:
                    gdf = gdf.set_crs(target_crs)
                gdf = gdf.to_crs(target_crs)
                if gdf.empty:
                    continue

                if batch_size and len(gdf) > batch_size:
                    ranges = range(0, len(gdf), batch_size)
                else:
                    ranges = range(0, len(gdf), len(gdf))

                for start in ranges:
                    batch = gdf.iloc[start : start + (batch_size or len(gdf))].copy()
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        batch_proj = batch.to_crs("EPSG:3857")
                        centroids = batch_proj.geometry.centroid
                        centroids_latlon = centroids.to_crs(target_crs)
                    xs = centroids_latlon.x.to_numpy()
                    ys = centroids_latlon.y.to_numpy()

                    cp_values = _sample_carbonplan_values(cp_subset, xs, ys, carbonplan_variables)
                    for name, values in cp_values.items():
                        batch[name] = values
                    batch["bp_usda"] = _sample_usda_values(usda_src, xs, ys, target_crs)

                    batch["risk_bp_2011"] = batch["bp_2011"] * batch["crps_scott"]
                    batch["risk_bp_2011_riley"] = batch["bp_2011_riley"] * batch["crps_scott"]
                    batch["risk_bp_usda"] = batch["bp_usda"] * batch["crps_scott"]

                    output_path = county_dir / (
                        "buildings.parquet"
                        if len(files) == 1 and not batch_size
                        else f"part-{part_idx:05d}.parquet"
                    )
                    batch.to_parquet(output_path, index=False)
                    part_idx += 1
    finally:
        usda_src.close()
        cp_ds.close()
