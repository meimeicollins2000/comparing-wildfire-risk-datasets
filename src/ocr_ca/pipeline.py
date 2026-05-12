from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict

from ocr_ca.boundaries import load_california_boundary
from ocr_ca.buildings import build_buildings_dataset
from ocr_ca.config import ensure_dir, load_config, resolve_path
from ocr_ca.logging import configure_logging
from ocr_ca.raster import (
    chunk_spatial,
    clip_dataarray_to_boundary,
    open_carbonplan_dataset,
    open_usda_raster,
    prepare_carbonplan_vars,
    reproject_match,
    write_cog,
)


def _output_paths(config_path: Path, config: Dict[str, dict]) -> Dict[str, Path]:
    outputs = config["outputs"]
    rasters_dir = resolve_path(config_path, outputs["rasters_dir"])
    buildings_dir = resolve_path(config_path, outputs["buildings_dir"]) / outputs["buildings_parquet"]
    cogs = {name: rasters_dir / filename for name, filename in outputs["cogs"].items()}
    return {
        "rasters_dir": rasters_dir,
        "buildings_dir": buildings_dir,
        "cogs": cogs,
    }


def prepare_rasters(config_path: Path) -> None:
    config = load_config(config_path)
    outputs = _output_paths(config_path, config)
    nodata = config["processing"]["nodata"]
    target_crs = config["project"]["target_crs"]
    chunk_size = config["processing"].get("chunk_size")

    boundary = load_california_boundary(config).to_crs(target_crs)
    boundary_bounds = boundary.total_bounds

    carbonplan_ds = open_carbonplan_dataset(config)
    cp_vars = config["data"]["carbonplan"]["variables"]
    cp_subset = prepare_carbonplan_vars(
        carbonplan_ds,
        [cp_vars["bp_2011"], cp_vars["bp_2011_riley"], cp_vars["crps_scott"]],
        target_crs,
    )
    cp_subset = chunk_spatial(cp_subset, chunk_size)

    crps_scott = cp_subset[cp_vars["crps_scott"]]
    crps_scott = clip_dataarray_to_boundary(crps_scott, boundary, boundary_bounds).astype(
        "float32"
    )

    bp_2011 = cp_subset[cp_vars["bp_2011"]]
    bp_2011 = clip_dataarray_to_boundary(bp_2011, boundary, boundary_bounds).astype("float32")
    write_cog(bp_2011, outputs["cogs"]["bp_2011"], nodata)

    bp_2011_riley = cp_subset[cp_vars["bp_2011_riley"]]
    bp_2011_riley = clip_dataarray_to_boundary(
        bp_2011_riley, boundary, boundary_bounds
    ).astype("float32")
    write_cog(bp_2011_riley, outputs["cogs"]["bp_2011_riley"], nodata)

    write_cog(crps_scott, outputs["cogs"]["crps_scott"], nodata)

    usda_uri = config["data"]["usda"]["s3_uri"]
    usda_da = open_usda_raster(usda_uri)
    usda_da = chunk_spatial(usda_da, chunk_size)
    boundary_usda = boundary.to_crs(usda_da.rio.crs)
    usda_bounds = boundary_usda.total_bounds
    usda_da = clip_dataarray_to_boundary(usda_da, boundary_usda, usda_bounds)
    usda_da = reproject_match(usda_da, crps_scott, config["processing"]["resampling"])
    usda_da = clip_dataarray_to_boundary(usda_da, boundary, boundary_bounds).astype(
        "float32"
    )
    write_cog(usda_da, outputs["cogs"]["bp_usda"], nodata)


def build_buildings(config_path: Path) -> None:
    config = load_config(config_path)
    outputs = _output_paths(config_path, config)
    ensure_dir(outputs["buildings_dir"])

    build_buildings_dataset(
        s3_uri=config["data"]["buildings"]["s3_uri"],
        output_dir=outputs["buildings_dir"],
        state_fips=config["project"]["state_fips"],
        carbonplan_config=config["data"]["carbonplan"],
        carbonplan_variables=config["data"]["carbonplan"]["variables"],
        usda_s3_uri=config["data"]["usda"]["s3_uri"],
        target_crs=config["project"]["target_crs"],
        keep_columns=config["data"]["buildings"]["keep_columns"] or None,
        batch_size=config["processing"].get("building_batch_size"),
    )


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(description="California climate risk pipeline")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/defaults.yaml"),
        help="Path to config YAML",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("prepare-rasters", help="Optional: materialize local CA rasters")
    subparsers.add_parser("build-buildings", help="Build CA building dataset (cloud-streamed)")
    subparsers.add_parser("run-all", help="Run cloud-streamed buildings build")

    args = parser.parse_args()
    if args.command == "prepare-rasters":
        prepare_rasters(args.config)
    elif args.command == "build-buildings":
        build_buildings(args.config)
    elif args.command == "run-all":
        build_buildings(args.config)


if __name__ == "__main__":
    main()
