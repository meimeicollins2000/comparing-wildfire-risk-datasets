# California Wildfire Climate Risk Comparison

A cloud-native Python pipeline that compares wildfire climate risk for California buildings across multiple burn probability datasets.

## Overview

This project builds on [CarbonPlan's Open Climate Risk](https://carbonplan.org/research/climate-risk) framework but focuses exclusively on California and enables comparison across different burn probability modeling approaches:

1. **CarbonPlan's wind-adjusted burn probability** (`bp_2011`)
2. **Riley et al.'s original burn probability** (`bp_2011_riley`)  
3. **USDA/ESPM-288 burn probability** (`bp_usda`)

For each, we compute **climate risk = burn probability × conditional risk to structures (Scott et al.)**

### Why Compare Burn Probability Datasets?

Different modeling approaches can yield significantly different risk estimates. This project enables:
- **Model comparison**: Quantify differences between approaches
- **Uncertainty assessment**: Understand how dataset choice affects conclusions
- **Validation**: Compare independently-developed models
- **Site-specific analysis**: See how risk ranking changes by dataset

## Key Features

- **☁️ Cloud-native**: Stream data directly from public S3 buckets (CarbonPlan, USDA)
- **🗺️ California-only**: Efficient filtering reduces memory and bandwidth usage
- **⚡ Fast**: Laptop-friendly (~30–60 min on standard internet connection)
- **🔄 Cloud-optimized outputs**: COG rasters and Parquet buildings for web distribution
- **📊 Building-level analysis**: Sample risk metrics at individual structures
- **🎯 Reproducible**: Configuration-driven, version-tracked data sources

## Quick Start

### Prerequisites

- Python 3.10+
- 2 GB RAM (for streaming execution)
- Good internet connection (S3 bandwidth ~100 MB/min)

### Installation

```bash
# Clone repository
git clone https://github.com/yourusername/cal-wildfire-risk.git
cd cal-wildfire-risk

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install package in development mode
pip install -e .
```

### Run the Pipeline

**Default: Cloud-streamed (no local raster files)**

```bash
python -m cal_wildfire_risk run --config config/defaults.yaml
```

This:
1. Streams raster data from cloud
2. Samples onto California building centroids
3. Writes outputs to `data/processed/buildings/`
4. Takes ~30–60 minutes on typical internet

**Optional: Materialize rasters locally**

```bash
python -m cal_wildfire_risk prepare-rasters --config config/defaults.yaml
```

Generates Cloud-Optimized GeoTIFFs:
- `risk_bp_2011_ca.tif` (3 variants of climate risk)
- `bp_2011_ca.tif`, `bp_2011_riley_ca.tif`, `bp_usda_ca.tif` (input datasets)
- `crps_scott_ca.tif` (conditional risk layer)

### Explore Results

**Quick statistics**:

```python
import geopandas as gpd
import pandas as pd

# Read California buildings with risk metrics
gdf = gpd.read_parquet("data/processed/buildings/buildings_ca_risk/**/*.parquet")

# Compare risk estimates across datasets
print(gdf[["bp_2011", "bp_2011_riley", "bp_usda", "crps_scott"]].describe())

# High-risk buildings (any dataset)
high_risk = gdf[(gdf["risk_bp_2011"] > 0.5) | 
                (gdf["risk_bp_2011_riley"] > 0.5) | 
                (gdf["risk_bp_usda"] > 0.5)]
print(f"High-risk buildings: {len(high_risk):,}")

# County-level comparison
county_risk = gdf.groupby("county_fips").agg({
    "risk_bp_2011": "mean",
    "risk_bp_2011_riley": "mean", 
    "risk_bp_usda": "mean"
})
print(county_risk.sort_values("risk_bp_2011", ascending=False).head(10))
```

**Fast SQL queries** (via DuckDB):

```python
import duckdb

query = """
SELECT 
    county_fips,
    COUNT(*) as n_buildings,
    AVG(risk_bp_2011) as avg_risk_cp,
    AVG(risk_bp_2011_riley) as avg_risk_riley,
    AVG(risk_bp_usda) as avg_risk_usda,
    AVG(risk_bp_2011) - AVG(risk_bp_usda) as diff_cp_vs_usda
FROM 'data/processed/buildings/buildings_ca_risk/**/*.parquet'
GROUP BY county_fips
ORDER BY n_buildings DESC;
"""

results = duckdb.sql(query).to_df()
print(results)
```

## Data Outputs

### Buildings Dataset (default output)

GeoParquet partitioned by county:

```
data/processed/buildings/buildings_ca_risk/
├── state_fips=06/
│   ├── county_fips=001/  (Alameda)
│   │   └── part-*.parquet
│   ├── county_fips=002/  (Alpine)
│   └── ...
```

**Columns**:
- Building geometry and ID
- `bp_2011`, `bp_2011_riley`, `bp_usda`: Burn probabilities (0–1)
- `crps_scott`: Conditional risk to structures
- `risk_bp_2011`, `risk_bp_2011_riley`, `risk_bp_usda`: Climate risk estimates
- Partitioning: `state_fips`, `county_fips`

### Climate Risk Rasters (optional)

Cloud-Optimized GeoTIFFs (if `prepare-rasters` is run):

```
data/processed/rasters/
├── risk_bp_2011_ca.tif           (computed: bp_2011 × crps)
├── risk_bp_2011_riley_ca.tif     (computed: bp_2011_riley × crps)
├── risk_bp_usda_ca.tif           (computed: bp_usda × crps)
├── bp_2011_ca.tif                (input)
├── bp_2011_riley_ca.tif          (input)
├── bp_usda_ca.tif                (input)
└── crps_scott_ca.tif             (input)
```

See [docs/outputs.md](docs/outputs.md) for complete schema.

## Documentation

- **[ARCHITECTURE.md](ARCHITECTURE.md)**: System design, module organization, data flow
- **[docs/configuration.md](docs/configuration.md)**: Configuration guide and examples
- **[docs/data-sources.md](docs/data-sources.md)**: Data provenance, licensing, citations
- **[docs/outputs.md](docs/outputs.md)**: Output schemas and analysis examples
- **[docs/pipeline.md](docs/pipeline.md)**: Detailed pipeline stages and commands

## Project Structure

```
.
├── README.md                      # This file
├── ARCHITECTURE.md               # System design
├── pyproject.toml               # Package configuration
├── config/
│   └── defaults.yaml            # Default pipeline config
├── docs/
│   ├── configuration.md          # Configuration guide
│   ├── data-sources.md          # Data attribution & licensing
│   ├── outputs.md               # Output schemas
│   └── pipeline.md              # Pipeline processing stages
├── src/cal_wildfire_risk/
│   ├── __init__.py
│   ├── cli.py                   # Command-line interface
│   ├── pipeline.py              # Main pipeline orchestration
│   ├── config/
│   │   ├── loader.py            # Config file loading
│   │   └── schema.py            # Pydantic validation
│   ├── data/
│   │   ├── boundaries.py        # CA boundary utilities
│   │   ├── sources.py           # Data source abstractions
│   │   └── schemas.py           # Output field definitions
│   ├── processing/
│   │   ├── rasters.py           # Raster operations
│   │   ├── alignment.py         # Spatial alignment verification
│   │   └── climate_risk.py      # Risk computation
│   └── outputs/
│       ├── formats.py           # COG/Parquet writing
│       └── validation.py        # Output validation
└── tests/                        # Unit and integration tests
```

## Configuration

The pipeline is configured via YAML. See [docs/configuration.md](docs/configuration.md) for details.

**Key settings**:

```yaml
project:
  state_fips: "06"           # California
  target_crs: "EPSG:4326"    # WGS84 for cloud hosting

data_sources:
  carbonplan:
    version: "v1.1.0"        # Specific CarbonPlan version
    variables:
      bp_2011: "bp_2011"
      bp_2011_riley: "bp_2011_riley"
      crps_scott: "crps_scott"
  
  usda:
    s3_uri: "s3://...BP_CA_cog.tif"

processing:
  spatial_chunk_size: 1024   # Dask chunk size (reduce if memory-limited)
  building_batch_size: 10000 # Buildings per batch
  resampling_method: "bilinear"

outputs:
  base_directory: "data/processed"
  rasters:
    enabled: true           # Materialize COGs?
  buildings:
    format: "GeoParquet"
    partition_by: ["state_fips", "county_fips"]
```

## Data Sources

All data is **publicly available**. No AWS credentials required.

| Dataset | Source | Format | Size (CA) |
|---------|--------|--------|-----------|
| Burn Probability (bp_2011) | CarbonPlan | Icechunk/Zarr | ~500 MB |
| Burn Probability (bp_2011_riley) | CarbonPlan | Icechunk/Zarr | ~500 MB |
| Conditional Risk (crps_scott) | CarbonPlan | Icechunk/Zarr | ~500 MB |
| Burn Probability (bp_usda) | USDA/ESPM-288 | COG | ~50 MB |
| Buildings | CarbonPlan | GeoParquet | ~500 MB |
| CA Boundary | US Census Bureau | Shapefile | ~1 MB |

See [docs/data-sources.md](docs/data-sources.md) for citations and licensing.

## Performance

**On a typical laptop** (4 cores, 8 GB RAM, 100 Mbps internet):

| Operation | Time | Memory | Disk |
|-----------|------|--------|------|
| Cloud-streamed (full) | 30–60 min | <2 GB | 100 MB |
| Prepare rasters | 15–30 min | 1–2 GB | 1–2 GB |
| Full pipeline | 50–90 min | <2 GB | 1–2 GB |

**Optimizations**:
- Streaming reduces memory footprint
- Dask chunking enables efficient parallel processing
- County-level partitioning allows distributed analysis

## Distribution

To host outputs on [Source Cooperative](https://source.coop):

```bash
# Upload rasters and buildings to S3
aws s3 sync data/processed/rasters s3://your-bucket/path/rasters \
    --acl public-read

aws s3 sync data/processed/buildings s3://your-bucket/path/buildings \
    --acl public-read
```

See [docs/outputs.md](docs/outputs.md) for cloud distribution details.

## Contributing

Contributions welcome! Areas for enhancement:

- [ ] Additional burn probability datasets
- [ ] Optimization for serverless environments
- [ ] Web visualization dashboard
- [ ] Uncertainty quantification
- [ ] Real-time fire perimeter integration

## License

This project is open-source. See individual data sources for licensing:
- CarbonPlan data: [CarbonPlan terms](https://docs.carbonplan.org/ocr/en/latest/access-data.html)
- USDA data: Public domain
- Census boundaries: Public domain

## Citation

```bibtex
@software{cal_wildfire_risk_2024,
  author = {Your Name},
  title = {California Wildfire Climate Risk Comparison},
  year = {2024},
  url = {https://github.com/yourusername/cal-wildfire-risk}
}
```

## Issues and Support

- **Questions**: Open an issue on GitHub
- **Data access issues**: See [docs/troubleshooting.md](docs/troubleshooting.md)
- **CarbonPlan questions**: Visit [CarbonPlan data docs](https://docs.carbonplan.org/ocr/en/latest/access-data.html)

## Related Work

- **CarbonPlan**: [Open Climate Risk](https://carbonplan.org/research/climate-risk)
- **Riley et al. (2015)**: [The relationship of large fire occurrence with weather](https://doi.org/10.1016/j.foreco.2015.07.025)
- **Source Cooperative**: [Public climate data hosting](https://source.coop)

   # Equivalent:
   python -m ocr_ca.pipeline --config config/defaults.yaml build-buildings
   ```

4. Optional: materialize local raster files if you need them:

   ```bash
   python -m ocr_ca.pipeline --config config/defaults.yaml prepare-rasters
   ```

## Dev container (Docker)

This repo includes a VS Code dev container with Python 3.10. To use it:

1. Install Docker Desktop and the VS Code "Dev Containers" extension.
2. In VS Code, run **Dev Containers: Reopen in Container**.
3. The container will install dependencies automatically on first start.

## Documentation

See:

- `docs\data-sources.md`
- `docs\pipeline.md`
- `docs\outputs.md`

## Notes

- Default `run-all` and `build-buildings` stream input data directly from cloud sources.
- `prepare-rasters` is optional and only needed if you want local COG outputs.
- Buildings output is written under `data/processed/buildings/buildings_ca_risk` by default.
- For lower-memory machines, install `dask[array]` and reduce `processing.chunk_size` in `config/defaults.yaml` (smaller chunks use less RAM but run slower).
- If the buildings step is still too heavy, reduce `processing.building_batch_size` to write smaller Parquet parts per county.
