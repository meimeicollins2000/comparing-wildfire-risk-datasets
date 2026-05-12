# Pipeline Processing Stages

## Overview

The pipeline processes climate risk data in stages, from raw cloud data to final analyzed outputs.

## Stage 1: Initialization and Validation

**Inputs**: Configuration file  
**Outputs**: Validated config, CA boundary geometry

```python
# Load and validate configuration
config = load_config("config/defaults.yaml")

# Verify data sources are accessible
verify_data_sources(config)

# Load California boundary for spatial filtering
ca_boundary = load_california_boundary(config)
```

**Checks**:
- Configuration file syntax and required keys
- S3 data sources are accessible and readable
- CarbonPlan Icechunk repository is available
- USDA COG has valid GeoTIFF structure

## Stage 2: Data Ingestion (Streaming)

**Inputs**: Cloud data sources (S3, Icechunk)  
**Outputs**: In-memory xarray Datasets with dask backing

### CarbonPlan Icechunk/Zarr

```python
# Open Icechunk repository
storage = icechunk.s3_storage(
    bucket="us-west-2.opendata.source.coop",
    prefix="carbonplan/carbonplan-ocr/output/fire-risk/tensor/production/v1.1.0/ocr.icechunk",
    region="us-west-2",
    anonymous=True
)
repo = icechunk.Repository.open(storage)
session = repo.readonly_session("main")
ds = xr.open_dataset(session.store, engine="zarr", chunks="auto")
```

**Variables loaded**:
- `bp_2011`: Burn probability (CarbonPlan wind-adjusted)
- `bp_2011_riley`: Burn probability (Riley et al. original)
- `crps_scott`: Conditional risk to structures

**Chunking**: Automatic dask chunking for memory efficiency

### USDA Cloud-Optimized GeoTIFF

```python
# Open USDA COG with rasterio/rioxarray
usda_da = rioxarray.open_rasterio(
    "/vsis3/us-west-2.opendata.source.coop/espm-288/espm-288-testing/BP_CA_cog.tif",
    masked=True,
    chunks="auto"
)
```

**Data**:
- Single band: Burn probability
- CRS: Check metadata (may require reprojection)

### CarbonPlan Buildings (GeoParquet)

```python
# List available county partitions for CA
counties = list_county_partitions(
    s3_uri="s3://us-west-2.opendata.source.coop/carbonplan/...",
    state_fips="06"
)

# Read each county's GeoParquet partition
for county_fips in counties:
    gdf = gpd.read_parquet(f"s3://.../state_fips=06/county_fips={county_fips}/*.parquet")
```

**Partitioning**: state_fips / county_fips (minimal data transfer)

## Stage 3: Spatial Preparation

**Inputs**: Raw rasters from cloud  
**Outputs**: Spatially aligned, clipped rasters in EPSG:4326

### Coordinate System Standardization

```python
# All rasters reprojected to target CRS (EPSG:4326)
for variable in [bp_2011, bp_2011_riley, crps_scott, usda]:
    if variable.rio.crs != "EPSG:4326":
        variable = variable.rio.reproject("EPSG:4326", resampling=Resampling.bilinear)
```

### Spatial Alignment Verification

```python
# Check that all rasters share the same grid
verify_spatial_alignment([bp_2011, bp_2011_riley, crps_scott, usda_reprojected])
# Raises error if grids differ
```

**Checks**:
- CRS matching
- Resolution matching (30m × 30m)
- Extent compatibility
- No-data value consistency

### Boundary Clipping

```python
# Clip all rasters to California boundary
for variable in [bp_2011, bp_2011_riley, crps_scott, usda]:
    variable = clip_dataarray_to_boundary(variable, ca_boundary)
```

**Result**: 4 rasters covering only California (reduced memory footprint)

## Stage 4: Climate Risk Computation

**Inputs**: Aligned rasters  
**Outputs**: 3 climate risk rasters

```python
# For each burn probability dataset, compute risk
risk_bp_2011 = bp_2011 * crps_scott
risk_bp_2011_riley = bp_2011_riley * crps_scott
risk_bp_usda = usda * crps_scott
```

**Formula**: `risk = burn_probability × conditional_risk_to_structures`

**Result**: 3 new raster layers at same resolution and extent

### Optional: Materialize as COGs

If `outputs.rasters.enabled: true`:

```python
write_cog(risk_bp_2011, "data/processed/rasters/risk_bp_2011_ca.tif")
write_cog(risk_bp_2011_riley, "data/processed/rasters/risk_bp_2011_riley_ca.tif")
write_cog(risk_bp_usda, "data/processed/rasters/risk_bp_usda_ca.tif")
```

**Format**:
- Cloud-Optimized GeoTIFF (COG)
- 512×512 tiling
- Deflate compression
- EPSG:4326 with metadata

## Stage 5: Building-Level Analysis

**Inputs**: Climate risk rasters, building geometries  
**Outputs**: Building dataset with sampled risk values

### Raster Sampling at Building Centroids

```python
for county_fips in ca_counties:
    # Load buildings for county
    buildings = gpd.read_parquet(f"s3://.../state_fips=06/county_fips={county_fips}/*.parquet")
    
    # Get centroid coordinates
    centroids = buildings.geometry.centroid
    xs, ys = centroids.x.values, centroids.y.values
    
    # Sample all rasters at centroid points
    buildings["bp_2011"] = sample_raster(bp_2011, xs, ys)
    buildings["bp_2011_riley"] = sample_raster(bp_2011_riley, xs, ys)
    buildings["bp_usda"] = sample_raster(usda, xs, ys)
    buildings["crps_scott"] = sample_raster(crps_scott, xs, ys)
    
    # Compute climate risk for each BP dataset
    buildings["risk_bp_2011"] = buildings["bp_2011"] * buildings["crps_scott"]
    buildings["risk_bp_2011_riley"] = buildings["bp_2011_riley"] * buildings["crps_scott"]
    buildings["risk_bp_usda"] = buildings["bp_usda"] * buildings["crps_scott"]
```

**Sampling method**: Nearest-neighbor lookup (efficient)  
**Batch processing**: County-by-county to manage memory

### Data Quality

- **Null values**: Filled with -9999 (no data marker)
- **Out-of-bounds**: Sampled values may be NaN if outside raster extent
- **Duplicates**: Not removed (use downstream if needed)

## Stage 6: Output Generation

**Inputs**: Sampled building data, optional materialized rasters  
**Outputs**: GeoParquet (buildings) + COGs (rasters)

### Building GeoParquet Output

```python
# Write per-county GeoParquet partitions
buildings.to_parquet(
    path="data/processed/buildings/buildings_ca_risk",
    partition_cols=["state_fips", "county_fips"],
    engine="pyarrow"
)
```

**Structure**:
```
buildings_ca_risk/
├── state_fips=06/
│   ├── county_fips=001/
│   │   ├── part-00000.parquet
│   │   ├── part-00001.parquet
│   └── county_fips=002/
│       └── part-00000.parquet
```

### Metadata and Statistics

```python
# Generate summary statistics
stats = {
    "total_buildings": len(buildings),
    "mean_risk_bp_2011": buildings["risk_bp_2011"].mean(),
    "median_risk_bp_2011": buildings["risk_bp_2011"].median(),
    "p95_risk_bp_2011": buildings["risk_bp_2011"].quantile(0.95),
    ...
}
save_json(stats, "data/processed/summary_statistics.json")

# Per-county summary
county_stats = buildings.groupby("county_fips").agg({
    "risk_bp_2011": ["mean", "std", "min", "max"],
    "risk_bp_2011_riley": [...],
    "risk_bp_usda": [...],
})
county_stats.to_csv("data/processed/county_statistics.csv")
```

## Pipeline Commands

### Run Full Pipeline (Cloud-Streamed)

**Recommended for laptops**:

```bash
python -m cal_wildfire_risk run --config config/defaults.yaml
```

Default behavior:
- Streams data from cloud
- No local raster files (except optional outputs)
- Materializes buildings GeoParquet
- Fast for laptops with good internet

### Materialize Rasters Locally

**For inspection or downstream analysis**:

```bash
python -m cal_wildfire_risk prepare-rasters --config config/defaults.yaml
```

Outputs:
- `data/processed/rasters/bp_2011_ca.tif`
- `data/processed/rasters/bp_2011_riley_ca.tif`
- `data/processed/rasters/bp_usda_ca.tif`
- `data/processed/rasters/crps_scott_ca.tif`
- `data/processed/rasters/risk_bp_2011_ca.tif`
- `data/processed/rasters/risk_bp_2011_riley_ca.tif`
- `data/processed/rasters/risk_bp_usda_ca.tif`

**Storage**: ~1–2 GB total for California

### Build Buildings Only

**Fast cloud-streamed path** (default):

```bash
python -m cal_wildfire_risk build-buildings --config config/defaults.yaml
```

## Performance Characteristics

| Operation | Time | Memory | Disk | Notes |
|-----------|------|--------|------|-------|
| Cloud-streamed (full) | 30–60 min | <2 GB | 100 MB | Dependent on internet speed |
| Prepare rasters | 15–30 min | 1–2 GB | 1–2 GB | One-time operation |
| Build buildings | 20–50 min | <1 GB | 100 MB | Majority of pipeline time |

**Streaming benefits**:
- No need to download full CONUS datasets
- CA boundary clipping reduces data transfer
- Dask chunking keeps memory bounded

## Troubleshooting

### Out of Memory

```bash
# Reduce chunk size
python -m cal_wildfire_risk run --config config/defaults.yaml \
    --chunk-size 512  # default: 1024
```

### Slow Performance

- **Check internet**: Verify S3 connectivity (`aws s3 ls`)
- **Reduce batch size**: `--building-batch-size 5000` (default: 10000)
- **Skip raster materialization**: Use cloud-streamed path only

### Data Source Errors

```bash
# Verify data sources before running
python -m cal_wildfire_risk validate --config config/defaults.yaml
```

See `docs/troubleshooting.md` for detailed debugging.
