# Quick Reference Guide

## Installation

```bash
# Clone and setup
git clone <your-repo>
cd cal-wildfire-risk

# Create environment
python -m venv .venv
source .venv/bin/activate

# Install
pip install -e ".[dev]"
```

## Running the Pipeline

```bash
# Validate configuration and data sources
python -m cal_wildfire_risk validate --config config/defaults.yaml

# Run full pipeline (default: cloud-streamed, ~30-60 min)
python -m cal_wildfire_risk run --config config/defaults.yaml

# Or step-by-step:
# 1. Prepare rasters (optional, materialize as COGs)
python -m cal_wildfire_risk prepare-rasters --config config/defaults.yaml

# 2. Build buildings dataset
python -m cal_wildfire_risk build-buildings --config config/defaults.yaml
```

## Exploring Results

```python
import geopandas as gpd
import pandas as pd

# Read all buildings
gdf = gpd.read_parquet("data/processed/buildings/buildings_ca_risk/**/*.parquet")

# Basic statistics
print(gdf[["bp_2011", "bp_2011_riley", "bp_usda", "crps_scott"]].describe())

# County-level summary
county_risk = gdf.groupby("county_fips")[["risk_bp_2011", "risk_bp_2011_riley", "risk_bp_usda"]].mean()
print(county_risk.sort_values("risk_bp_2011", ascending=False).head(10))

# High-risk buildings
high_risk = gdf[gdf["risk_bp_2011"] > 0.5]
print(f"High-risk buildings: {len(high_risk):,}")
```

## Configuration

**Edit `config/defaults.yaml` to**:

1. **Add new burn probability dataset**:
```yaml
datasets:
  burn_probability:
    - name: "bp_new"
      label: "New Dataset"
      source: "new_source"
      variable: "new_var"
```

2. **Change output directory**:
```yaml
outputs:
  base_directory: "/custom/path/processed"
```

3. **Reduce memory usage**:
```yaml
processing:
  spatial_chunk_size: 512        # default: 1024
  building_batch_size: 5000      # default: 10000
```

4. **Use development config** (smaller chunks):
```bash
python -m cal_wildfire_risk run --config config/development.yaml
```

## Package Structure

```
cal_wildfire_risk/
├── config/           # Configuration loading and validation
├── data/            # Data sources and boundaries
├── processing/      # Rasters, alignment, climate risk
├── outputs/         # Output formats and validation
├── cli.py          # Command-line interface
└── pipeline.py     # Main pipeline orchestration
```

## Key Functions

### Configuration
```python
from cal_wildfire_risk.config import load_config, ensure_dir

config = load_config("config/defaults.yaml")
ensure_dir(config.outputs.base_directory)
```

### Data
```python
from cal_wildfire_risk.data import (
    load_california_boundary,
    verify_data_sources,
)

boundary = load_california_boundary(config)
verify_data_sources(config)  # Pre-flight checks
```

### Processing
```python
from cal_wildfire_risk.processing import (
    open_carbonplan_dataset,
    open_usda_raster,
    compute_climate_risk,
    verify_spatial_alignment,
)

cp_ds = open_carbonplan_dataset(config)
usda = open_usda_raster(config.data_sources.usda.s3_uri)
risk = compute_climate_risk(bp, crps)
verify_spatial_alignment([bp, crps, usda])
```

### Outputs
```python
from cal_wildfire_risk.outputs import (
    write_buildings_geoparquet,
    validate_building_dataset,
)

validate_building_dataset(gdf)
write_buildings_geoparquet(gdf, "data/processed/buildings")
```

## Output Formats

### Climate Risk Rasters (if `prepare-rasters` is run)
```
data/processed/rasters/
├── bp_2011_ca.tif               # Input: CarbonPlan BP
├── bp_2011_riley_ca.tif         # Input: Riley et al. BP
├── bp_usda_ca.tif               # Input: USDA BP (resampled)
├── crps_scott_ca.tif            # Input: Conditional risk
├── risk_bp_2011_ca.tif          # Computed: bp_2011 × crps
├── risk_bp_2011_riley_ca.tif    # Computed: bp_2011_riley × crps
└── risk_bp_usda_ca.tif          # Computed: bp_usda × crps
```

### Building Dataset (always generated)
```
data/processed/buildings/buildings_ca_risk/
├── state_fips=06/
│   ├── county_fips=001/
│   │   ├── part-00000.parquet
│   │   └── part-00001.parquet
│   └── county_fips=002/
│       └── part-00000.parquet
```

**Columns**:
- `building_id`, `geometry`, `state_fips`, `county_fips`
- `bp_2011`, `bp_2011_riley`, `bp_usda` (burn probabilities)
- `crps_scott` (conditional risk to structures)
- `risk_bp_2011`, `risk_bp_2011_riley`, `risk_bp_usda` (climate risk)

## Development

```bash
# Run tests
pytest tests/ -v

# Format code
black src/ tests/

# Lint
ruff check src/ tests/ --fix

# Type check
mypy src/

# Setup pre-commit hooks
pre-commit install

# Run with verbose logging
python -m cal_wildfire_risk --verbose run --config config/defaults.yaml
```

## Data Sources

| Dataset | Type | Location |
|---------|------|----------|
| CarbonPlan BP | Icechunk/Zarr | S3 (public) |
| USDA BP | COG | S3 (public) |
| CRPS | Icechunk/Zarr | S3 (public) |
| Buildings | GeoParquet | S3 (public) |
| CA Boundary | Shapefile | Census Bureau |

**All data is public - no credentials needed**

## Troubleshooting

### S3 Access Issues
```bash
# Check connectivity
aws s3 ls s3://us-west-2.opendata.source.coop/

# Or check from Python
from cal_wildfire_risk.data import verify_data_sources
verify_data_sources(config, verbose=True)
```

### Memory Issues
```yaml
# Reduce chunk sizes in config
processing:
  spatial_chunk_size: 512
  building_batch_size: 5000
```

### Slow Performance
- Check internet connection (need ~100 MB/min)
- Use development config with smaller chunks
- Reduce batch size

### Data Alignment Errors
```python
from cal_wildfire_risk.processing import verify_spatial_alignment
verify_spatial_alignment(rasters)  # Raises helpful error
```

## Common Commands

```bash
# Full pipeline with defaults
python -m cal_wildfire_risk run --config config/defaults.yaml

# Development run (smaller chunks, faster)
python -m cal_wildfire_risk run --config config/development.yaml

# Just validate without processing
python -m cal_wildfire_risk validate --config config/defaults.yaml

# Just materialize rasters locally
python -m cal_wildfire_risk prepare-rasters --config config/defaults.yaml

# Verbose output for debugging
python -m cal_wildfire_risk --verbose run --config config/defaults.yaml
```

## Documentation

- **README.md** - Project overview and quick start
- **ARCHITECTURE.md** - System design and data flow
- **docs/configuration.md** - Configuration guide
- **docs/data-sources.md** - Data attribution and licenses
- **docs/outputs.md** - Output schemas with examples
- **docs/pipeline.md** - Detailed processing stages
- **DEVELOPMENT.md** - Development setup guide
- **REDESIGN_SUMMARY.md** - Complete redesign documentation

## Resources

- [CarbonPlan Data Docs](https://docs.carbonplan.org/ocr/en/latest/access-data.html)
- [xarray Documentation](https://docs.xarray.dev/)
- [GeoPandas Documentation](https://geopandas.org/)
- [Pydantic Validation](https://docs.pydantic.dev/)
- [rasterio Documentation](https://rasterio.readthedocs.io/)
