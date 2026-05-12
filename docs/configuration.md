# Configuration Guide

## Configuration File Format

Configuration is specified in YAML. The default configuration is at `config/defaults.yaml`.

### Project Metadata

```yaml
project:
  name: california-wildfire-risk-comparison
  description: Climate risk comparison across burn probability datasets for California
  state_abbrev: CA
  state_fips: "06"  # FIPS code for California
  target_crs: "EPSG:4326"  # WGS84 for cloud compatibility
  version: "1.0.0"  # Schema version for reproducibility
```

**state_fips**: Standard state FIPS code used to filter partitioned cloud datasets
**target_crs**: All rasters are reprojected to this CRS. EPSG:4326 (WGS84) is recommended for cloud hosting

### Data Sources

#### CarbonPlan Raster Data (Icechunk/Zarr)

```yaml
data:
  carbonplan:
    # Icechunk repository endpoint
    bucket: "us-west-2.opendata.source.coop"
    prefix: "carbonplan/carbonplan-ocr/output/fire-risk/tensor/production/v1.1.0/ocr.icechunk"
    region: "us-west-2"
    anonymous: true  # Source Cooperative data is public
    
    # Named variables and their corresponding field names in Icechunk
    variables:
      bp_2011: "bp_2011"  # Wind-adjusted Riley et al. (CarbonPlan version)
      bp_2011_riley: "bp_2011_riley"  # Original Riley et al.
      crps_scott: "crps_scott"  # Scott et al. conditional risk
```

Variable names must match exactly what's in the Icechunk store. These are verified at runtime.

#### USDA Burn Probability (Cloud-Optimized GeoTIFF)

```yaml
  usda:
    s3_uri: "s3://us-west-2.opendata.source.coop/espm-288/espm-288-testing/BP_CA_cog.tif"
    # This is a single TIFF file (not partitioned)
    # GDAL/rasterio will automatically handle cloud access
```

#### CarbonPlan Buildings (GeoParquet)

```yaml
  buildings:
    s3_uri: "s3://us-west-2.opendata.source.coop/carbonplan/carbonplan-ocr/output/fire-risk/vector/production/v1.1.0/geoparquet/buildings.parquet"
    # Partitioned by state_fips and county_fips
    # Only California (state_fips=06) partitions are read
    columns_to_keep:
      - geometry
      - building_id  # May vary by CarbonPlan version
```

#### Administrative Boundaries

```yaml
  boundaries:
    # California boundary from US Census Bureau TIGER/Line
    source_url: "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_state_500k.zip"
    filter_field: "STUSPS"
    filter_value: "CA"
    # This is fetched, cached locally in .cache/, and used for clipping
```

### Burn Probability Datasets

Each burn probability dataset definition specifies how to compute climate risk:

```yaml
datasets:
  burn_probability:
    - name: "bp_2011"
      label: "CarbonPlan (Wind-Adjusted)"
      source: "carbonplan"
      variable: "bp_2011"
      description: "Wind-adjusted version of Riley et al. burn probability"
      
    - name: "bp_2011_riley"
      label: "Riley et al. (Original)"
      source: "carbonplan"
      variable: "bp_2011_riley"
      description: "Original Riley et al. burn probability dataset"
      
    - name: "bp_usda"
      label: "USDA/ESPM-288"
      source: "usda"
      description: "USDA fire modeling dataset"
```

Each dataset gets a corresponding climate risk output: `risk_<name>`.

### Processing Parameters

```yaml
processing:
  # Data type and fill value for output rasters
  nodata_value: -9999
  output_dtype: "float32"
  
  # Resampling method when aligning rasters to different grids
  resampling_method: "bilinear"  # or "nearest"
  
  # Spatial chunking for dask (reduces memory usage on large rasters)
  spatial_chunk_size: 1024  # pixels per chunk
  
  # Building sampling batch size
  building_batch_size: 10000  # buildings per batch
  
  # Verify spatial alignment of all input rasters
  verify_alignment: true
```

**resampling_method**: Use "bilinear" for continuous data like probabilities; "nearest" for categorical data

**verify_alignment**: When true, pipeline checks that all rasters share the same grid. Raises error if mismatch detected.

### Output Configuration

```yaml
outputs:
  # Base directory for all outputs (relative to project root)
  base_directory: "data/processed"
  
  # Raster outputs (optional - default is to skip materialization)
  rasters:
    enabled: true
    directory: "data/processed/rasters"
    format: "COG"  # Cloud-Optimized GeoTIFF
    compression: "deflate"
    files:
      - name: "bp_2011_ca.tif"
        description: "Burn probability: CarbonPlan wind-adjusted"
      - name: "bp_2011_riley_ca.tif"
        description: "Burn probability: Riley et al. original"
      - name: "bp_usda_ca.tif"
        description: "Burn probability: USDA"
      - name: "crps_scott_ca.tif"
        description: "Conditional risk to structures: Scott et al."
      - name: "risk_bp_2011_ca.tif"
        description: "Climate risk: bp_2011 × crps_scott"
      - name: "risk_bp_2011_riley_ca.tif"
        description: "Climate risk: bp_2011_riley × crps_scott"
      - name: "risk_bp_usda_ca.tif"
        description: "Climate risk: bp_usda × crps_scott"
  
  # Building-level outputs (always generated)
  buildings:
    directory: "data/processed/buildings"
    format: "GeoParquet"
    partition_by:
      - "state_fips"
      - "county_fips"
    filename_pattern: "buildings_ca_risk"
```

**format**: "COG" for cloud-optimized GeoTIFF or "GeoParquet" for vector buildings
**partition_by**: Partitioning scheme for distributed storage (faster filtering)

### Example Environment-Specific Configurations

#### Cloud Execution (AWS Lambda)

```yaml
project:
  target_crs: "EPSG:4326"

processing:
  spatial_chunk_size: 512  # Smaller chunks for memory-constrained environment
  building_batch_size: 5000
  verify_alignment: true

outputs:
  base_directory: "/tmp/outputs"  # Temporary storage only
  rasters:
    enabled: false  # Skip raster materialization on serverless
  buildings:
    directory: "/tmp/outputs/buildings"
```

#### Local Development

```yaml
processing:
  spatial_chunk_size: 2048  # Larger chunks for workstation
  building_batch_size: 50000
  verify_alignment: true

outputs:
  base_directory: "data/processed"
  rasters:
    enabled: true  # Materialize for inspection
```

## Validation

Configuration is validated at load time using Pydantic schemas (see `src/cal_wildfire_risk/config/schema.py`).

Common validation errors:
- Invalid FIPS code (must be numeric string)
- Invalid CRS string (must be EPSG code or WKT)
- Missing required keys
- Invalid S3 URIs
- Conflicting output settings

## Adding New Datasets

To add a new burn probability dataset:

1. Add configuration in `config/defaults.yaml`:
```yaml
data:
  new_source:
    s3_uri: "s3://bucket/path/to/dataset.tif"
```

2. Update `datasets.burn_probability` section:
```yaml
datasets:
  burn_probability:
    - name: "bp_new"
      source: "new_source"
      variable: "new_dataset"
```

3. Pipeline automatically generates `risk_bp_new` output

No code changes required - configuration is data-driven.
