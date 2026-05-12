# Output Datasets and Schemas

## Overview

This pipeline produces two types of outputs:

1. **Climate Risk Rasters** (optional, Cloud-Optimized GeoTIFFs)
2. **Building-Level Dataset** (GeoParquet, partitioned by county)

## Climate Risk Rasters

### Description

Climate risk is computed as:

```
climate_risk = burn_probability × conditional_risk_to_structures (crps)
```

For each of the three burn probability datasets, a corresponding climate risk raster is produced:

| Output | Inputs | Description |
|--------|--------|---|
| `risk_bp_2011_ca.tif` | bp_2011 × crps_scott | CarbonPlan wind-adjusted risk |
| `risk_bp_2011_riley_ca.tif` | bp_2011_riley × crps_scott | Riley et al. original risk |
| `risk_bp_usda_ca.tif` | bp_usda × crps_scott | USDA-modeled risk |

Plus the input rasters:

| Output | Description |
|--------|---|
| `bp_2011_ca.tif` | CarbonPlan wind-adjusted burn probability |
| `bp_2011_riley_ca.tif` | Riley et al. burn probability |
| `bp_usda_ca.tif` | USDA burn probability (resampled) |
| `crps_scott_ca.tif` | Scott et al. conditional risk to potential structures |

### Technical Specifications

**Format**: Cloud-Optimized GeoTIFF (COG)
**Coordinate System**: EPSG:4326 (WGS84)
**Resolution**: 30m × 30m
**Data Type**: float32
**No Data Value**: -9999
**Compression**: Deflate (lossless)
**Tiling**: 512×512 (optimized for cloud access)
**Extent**: California state boundary (clipped)

### Using Rasters

```python
import rioxarray

# Open with rioxarray
da = rioxarray.open_rasterio("risk_bp_2011_ca.tif")

# Extract statistics
print(f"Min: {float(da.min()):.4f}")
print(f"Max: {float(da.max()):.4f}")
print(f"Mean: {float(da.mean()):.4f}")

# Sample at a point (lon, lat)
lon, lat = -120.5, 35.0
value = float(da.sel(x=lon, y=lat, method='nearest').values)

# Convert to cloud-friendly format for distribution
da.rio.to_raster(
    "risk_bp_2011_ca_optimized.tif",
    driver="COG",
    COMPRESS="DEFLATE"
)
```

### Comparison Example

To compare risk estimates across the three datasets:

```python
import xarray as xr

risk_2011 = rioxarray.open_rasterio("risk_bp_2011_ca.tif").squeeze()
risk_riley = rioxarray.open_rasterio("risk_bp_2011_riley_ca.tif").squeeze()
risk_usda = rioxarray.open_rasterio("risk_bp_usda_ca.tif").squeeze()

# Compute differences
diff_2011_vs_riley = (risk_2011 - risk_riley) / risk_riley * 100  # % difference
diff_2011_vs_usda = (risk_2011 - risk_usda) / risk_usda * 100

print(f"Risk 2011 vs Riley: {float(diff_2011_vs_riley.mean()):.1f}% avg difference")
print(f"Risk 2011 vs USDA: {float(diff_2011_vs_usda.mean()):.1f}% avg difference")
```

## Building-Level Dataset

### Description

The primary output is a GeoParquet dataset with building geometries and risk metrics. Each record represents one building and includes:

- **Geometry**: Building footprint or centroid
- **Identification**: Building ID, address, parcel attributes
- **Burn Probability**: Three estimates (`bp_2011`, `bp_2011_riley`, `bp_usda`)
- **Conditional Risk**: Single CRPS value (`crps_scott`)
- **Climate Risk**: Three computed values (`risk_bp_2011`, `risk_bp_2011_riley`, `risk_bp_usda`)

### Schema

**File Format**: Apache Parquet with embedded GeoArrow geometry  
**Partitioning**: `state_fips=06/county_fips=<FIPS_CODE>/`  
**Encoding**: UTF-8 text, nullable values for missing data  

#### Column Definitions

| Column | Type | Unit | Description |
|--------|------|------|---|
| `building_id` | string | — | Unique identifier (from CarbonPlan) |
| `geometry` | geometry | — | Building footprint or centroid (WGS84) |
| `state_fips` | string | — | State FIPS code (always "06" for CA) |
| `county_fips` | string | — | County FIPS code (01–58 for CA counties) |
| `bp_2011` | float | probability | Burn probability, CarbonPlan wind-adjusted (0–1) |
| `bp_2011_riley` | float | probability | Burn probability, Riley et al. original (0–1) |
| `bp_usda` | float | probability | Burn probability, USDA model (0–1) |
| `crps_scott` | float | risk | Conditional risk to potential structures (0–1 scale) |
| `risk_bp_2011` | float | risk index | Climate risk: bp_2011 × crps_scott |
| `risk_bp_2011_riley` | float | risk index | Climate risk: bp_2011_riley × crps_scott |
| `risk_bp_usda` | float | risk index | Climate risk: bp_usda × crps_scott |

### Data Quality Notes

- **Null values**: May occur if sampling falls outside raster extent; filter before analysis
- **Duplicates**: CarbonPlan building dataset may contain duplicate records; deduplicate if needed
- **Geometry**: May be point (centroid) or polygon depending on CarbonPlan version
- **Spatial coverage**: ~95–99% of CA buildings; some rural/unmapped areas may be missing

### Reading the Dataset

**Python (GeoPandas)**:

```python
import geopandas as gpd
import pandas as pd

# Read a single county
gdf = gpd.read_parquet(
    "buildings_ca_risk/state_fips=06/county_fips=001/part-*.parquet"
)

# Aggregate to county level
by_county = gdf.groupby("county_fips").agg({
    "bp_2011": ["mean", "std"],
    "crps_scott": ["mean", "std"],
    "risk_bp_2011": ["mean", "std"],
})

# Filter high-risk buildings
high_risk = gdf[gdf["risk_bp_2011"] > 0.5]
```

**DuckDB (fast SQL queries)**:

```python
import duckdb

# Query across all partitions
query = """
SELECT 
    county_fips,
    COUNT(*) as building_count,
    AVG(risk_bp_2011) as avg_risk,
    PERCENTILE_CONT(0.9)(risk_bp_2011) as p90_risk,
    MAX(risk_bp_2011) as max_risk
FROM 'buildings_ca_risk/**/*.parquet'
GROUP BY county_fips
ORDER BY avg_risk DESC;
"""

results = duckdb.query(query).to_df()
```

**R (arrow)**:

```r
library(arrow)
library(dplyr)

# Open dataset as Arrow table
dataset <- open_dataset("buildings_ca_risk/")

# Query with dplyr
summary <- dataset %>%
  group_by(county_fips) %>%
  summarise(
    n_buildings = n(),
    mean_risk = mean(risk_bp_2011),
    q90_risk = quantile(risk_bp_2011, 0.9)
  ) %>%
  arrange(desc(mean_risk)) %>%
  collect()
```

### Partitioning

Output is partitioned by `state_fips` and `county_fips` for efficient filtering:

```
buildings_ca_risk/
├── state_fips=06/
│   ├── county_fips=001/  (Alameda County)
│   │   ├── part-00000.parquet
│   │   └── part-00001.parquet
│   ├── county_fips=002/  (Alpine County)
│   │   └── part-00000.parquet
│   └── ...
```

**Benefits of partitioning**:
- Efficient county-level filtering (minimal data read)
- Parallel processing across counties
- Automatic partition discovery in tools like Dask, Spark, DuckDB

### Statistics Summary

After running the pipeline, a summary statistics file is generated:

```
outputs/
├── summary_statistics.json  # Aggregate stats across all buildings
├── county_statistics.csv    # Per-county risk metrics
└── comparison_metrics.csv   # Comparison of the three BP datasets
```

### Cloud Distribution

For hosting on Source Cooperative or similar:

1. **Rasters**: Upload to S3 as COGs with public-read ACL
2. **Buildings**: Upload to S3 as partitioned Parquet with public-read ACL

```bash
# Example: Upload to Source Cooperative
aws s3 sync \
    data/processed/rasters \
    s3://source-coop-bucket/path/to/rasters \
    --acl public-read \
    --no-progress

aws s3 sync \
    data/processed/buildings \
    s3://source-coop-bucket/path/to/buildings \
    --acl public-read \
    --no-progress
```

### Versioning

Outputs are versioned through:
- **Configuration hash**: Included in output metadata
- **Data source versions**: Tracked in `config/defaults.yaml`
- **Output timestamp**: File modification time
- **Schema version**: Included in Parquet metadata

This ensures reproducibility and enables tracking of changes over time.
