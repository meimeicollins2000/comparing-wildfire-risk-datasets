# Project Architecture

## Overview

This project compares wildfire climate risk for California buildings using different burn probability datasets. It implements a cloud-native, streaming-first pipeline that:

1. **Retrieves data** from public cloud sources (CarbonPlan, USDA)
2. **Computes climate risk** as burn probability × conditional risk to structures (cRPS)
3. **Samples rasters** onto building centroids
4. **Produces cloud-optimized outputs** for distribution and downstream analysis

## Key Design Principles

- **Cloud-native**: Stream data directly from S3 without local materialization (by default)
- **California-only**: Filter to California's boundaries at all stages to reduce memory usage
- **Pluggable datasets**: Easy to swap burn probability datasets without changing pipeline logic
- **Spatial alignment**: Verify and enforce that all rasters use the same grid
- **COG-ready**: Output formats support efficient cloud access via HTTP range requests

## Data Flow

```
Source Data (S3, Cloud)
    ↓
Load & Configure (boundary, CRS, resolution)
    ├─ CarbonPlan Icechunk/Zarr (burn probability)
    ├─ CarbonPlan Icechunk/Zarr (cRPS)
    ├─ USDA COG (burn probability)
    └─ CarbonPlan GeoParquet (buildings)
    ↓
Clip to CA Boundary (memory-efficient streaming)
    ↓
Compute Climate Risk Rasters (bp × crps, 3 variants)
    ↓
    ├─ Optional: Save climate risk COGs locally
    └─ Sample onto building geometries
    ↓
Output (GeoParquet + COGs)
```

## Module Organization

```
src/cal_wildfire_risk/
├── config/              # Configuration loading and validation
│   ├── schema.py       # Pydantic models for configuration validation
│   └── loader.py       # Config file parsing
├── data/               # Data access and retrieval
│   ├── boundaries.py   # California boundary utilities
│   ├── sources.py      # Data source abstractions
│   └── schemas.py      # Data schema definitions (output fields)
├── processing/         # Core computational logic
│   ├── rasters.py      # Raster operations (clip, resample, compute)
│   ├── alignment.py    # Spatial alignment verification
│   └── climate_risk.py # Climate risk computation (bp × crps)
├── outputs/            # Output generation
│   ├── formats.py      # COG and GeoParquet writing
│   └── validation.py   # Output validation
├── pipeline.py         # Main pipeline orchestration
└── cli.py             # Command-line interface
```

## Processing Stages

### 1. Data Ingestion
- **CarbonPlan Icechunk**: Icechunk-backed Zarr for efficient cloud streaming
- **USDA COG**: GeoTIFF with cloud-optimized layout
- **Buildings**: Arrow/Parquet for efficient columnar access

### 2. Spatial Preparation
- Load California administrative boundary (TIGER/Line from Census Bureau)
- Reproject all inputs to target CRS (EPSG:4326, WGS84)
- Verify spatial alignment (matching grid, resolution, extent)

### 3. Climate Risk Computation
For each burn probability dataset:
- Sample burn probability at 30m resolution
- Sample cRPS at 30m resolution
- Compute: `climate_risk = burn_probability × crps`
- Result: 3 climate risk rasters (one per BP dataset)

### 4. Building-Level Analysis
- Load building geometries for California
- For each building:
  - Extract centroid coordinates
  - Sample all rasters at centroid point
  - Store: bp_2011, bp_2011_riley, bp_usda, crps_scott
  - Store: risk_bp_2011, risk_bp_2011_riley, risk_bp_usda
- Partition output by county (efficient for distributed analysis)

### 5. Output Generation
**Rasters** (optional):
- `bp_2011_ca.tif` - CarbonPlan wind-adjusted burn probability
- `bp_2011_riley_ca.tif` - Riley et al. burn probability
- `bp_usda_ca.tif` - USDA burn probability
- `crps_scott_ca.tif` - Conditional risk to structures
- `risk_bp_2011_ca.tif` - Climate risk (bp_2011 × crps)
- `risk_bp_2011_riley_ca.tif` - Climate risk (bp_2011_riley × crps)
- `risk_bp_usda_ca.tif` - Climate risk (bp_usda × crps)

**Buildings** (default):
- `buildings_ca_risk/state_fips=06/county_fips=*/part-*.parquet` - GeoParquet with risk metrics

## Configuration

Configuration is YAML-based and validated using Pydantic schemas. See `docs/configuration.md` for details.

Key sections:
- `project`: Scope, CRS, administrative boundaries
- `data_sources`: Data URIs, credentials, dataset metadata
- `datasets`: Definition of burn probability variants
- `processing`: Algorithm parameters (resampling, chunking, batch sizes)
- `outputs`: Output paths, formats, naming conventions

## Performance Considerations

- **Default**: Cloud-streamed execution (no local files except outputs)
- **Memory**: Uses dask chunks to stream large rasters
- **Bandwidth**: Icechunk reduces number of requests; COGs enable range requests
- **Parallelization**: Building sampling uses configurable batch processing

## Versioning Strategy

Outputs include explicit version tracking:
- Configuration version (for reproducibility)
- Input dataset versions (source URLs/S3 paths)
- Output schema version (for downstream compatibility)

## Testing Strategy

- Unit tests for individual functions (geometry operations, sampling)
- Integration tests for full pipeline runs
- Data validation tests (schema, spatial integrity, value ranges)
- Comparison tests (verify outputs match expected distributions)

See `tests/` directory for implementation.
