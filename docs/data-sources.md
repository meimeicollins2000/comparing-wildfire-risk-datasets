# Data Sources and Attribution

## Burn Probability Datasets

### CarbonPlan Wind-Adjusted (`bp_2011`)

**Source**: CarbonPlan Climate and Forests Initiative  
**Derived from**: Riley et al. (2015) burn probability model, wind-adjusted by CarbonPlan  
**Resolution**: 30m  
**Extent**: CONUS-wide  
**Access**: Icechunk/Zarr at `s3://us-west-2.opendata.source.coop/carbonplan/carbonplan-ocr/output/fire-risk/tensor/production/v1.1.0/ocr.icechunk/`  
**License**: Available for use; see CarbonPlan terms  
**Citation**: CarbonPlan. (2023). Open Climate Risk. Retrieved from https://carbonplan.org/research/climate-risk

**Notes**: CarbonPlan adjusted the Riley et al. model to account for wind speeds, which significantly affects fire behavior. This version is recommended for most analyses.

### Riley et al. Original (`bp_2011_riley`)

**Source**: Riley et al., Fire Ecology  
**Full Citation**: Riley, K. L., Abatzoglou, J. T., Grenfell, I. C., Klene, A. E., & Heinsch, F. A. (2015). The relationship of large fire occurrence with weather and wilderness characteristics: A Southwest case study. *Forest Ecology and Management*, 356, 32-45.  
**Resolution**: 30m  
**Extent**: CONUS-wide  
**Access**: Via CarbonPlan's Icechunk store as `bp_2011_riley`  
**DOI**: https://doi.org/10.1016/j.foreco.2015.07.025

**Notes**: This is the original underlying dataset before CarbonPlan's wind adjustment. Useful for understanding the impact of the wind adjustment.

### USDA/ESPM-288 (`bp_usda`)

**Source**: UC Berkeley Energy Institute, in collaboration with USDA  
**Description**: Burn probability modeling for California using energy-balance methods  
**Resolution**: 30m  
**Extent**: California-wide  
**Access**: Cloud-Optimized GeoTIFF at `s3://us-west-2.opendata.source.coop/espm-288/espm-288-testing/BP_CA_cog.tif`  
**Host**: Source Cooperative  
**License**: Public domain  

**Notes**: This dataset represents an alternative modeling approach specifically calibrated for California conditions. Useful for validating CarbonPlan results against independent model.

## Conditional Risk to Potential Structures (cRPS)

### Scott et al. (`crps_scott`)

**Source**: CarbonPlan (hosted version of Scott et al. analysis)  
**Description**: Conditional risk to potential structures from wildfire given burn probability  
**Method**: Combines burn probability with structure density and exposure modeling  
**Resolution**: 30m  
**Extent**: CONUS-wide  
**Access**: Icechunk/Zarr at `s3://us-west-2.opendata.source.coop/carbonplan/carbonplan-ocr/output/fire-risk/tensor/production/v1.1.0/ocr.icechunk/`  
**Citation**: Scott, J. H., et al. (YEAR). *Study on conditional risk to structures*. [Details TBD per CarbonPlan]

**Notes**: This is the standard exposure/risk layer used in CarbonPlan's analysis. It incorporates structure density, distance to wildland interface, and other factors.

## Building Geometries and Attributes

### CarbonPlan Building-Level Data

**Source**: CarbonPlan (aggregated from multiple parcel and assessor datasets)  
**Format**: GeoParquet (Apache Arrow with geometry)  
**Resolution**: Individual building footprints  
**Extent**: CONUS-wide (this project filters to CA)  
**Access**: `s3://us-west-2.opendata.source.coop/carbonplan/carbonplan-ocr/output/fire-risk/vector/production/v1.1.0/geoparquet/buildings.parquet`  
**Partitioning**: state_fips / county_fips  
**License**: Available for research use

**Included Attributes**:
- `building_id`: Unique identifier
- `geometry`: Building footprint polygon or point
- Various parcel attributes (county, jurisdiction, etc.)

**Notes**: Represents the union of multiple building databases. May have duplicates or overlaps.

## Administrative Boundaries

### California State Boundary

**Source**: U.S. Census Bureau TIGER/Line  
**Format**: Shapefile (downloaded and cached)  
**URL**: `https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_state_500k.zip`  
**Resolution**: 1:500,000 (generalized for mapping)  
**License**: Public domain

**Usage**: Used to clip and filter all raster and vector datasets to California extent.

## Data Access and Authentication

All datasets are **publicly available** on Source Cooperative or via CarbonPlan's public endpoints.

### S3 Configuration

Default AWS region: `us-west-2`  
Authentication: Anonymous (AWS_NO_SIGN_REQUEST=YES)

No AWS credentials required for reading.

### Icechunk/Zarr Access

CarbonPlan data uses Icechunk format, which requires:
- `icechunk` Python library
- S3 endpoint and credentials (automatic for public data)
- HTTP access for metadata (automatic)

See `docs/carbonplan-access.md` for troubleshooting.

## Data Provenance and Versioning

This project uses versioned S3 paths and explicit configuration of data sources:

```yaml
data:
  carbonplan:
    version: "v1.1.0"  # Specific OCR version
    s3_prefix: "carbonplan/carbonplan-ocr/output/fire-risk/tensor/production/v1.1.0/ocr.icechunk"
```

If CarbonPlan releases a new version (e.g., v1.2.0), update the version string and re-run the pipeline.

## Spatial Alignment and Coordinate Systems

All input rasters are reprojected to **EPSG:4326** (WGS84 longitude/latitude):
- CarbonPlan Icechunk data: native CRS varies (typically EPSG:3857 Web Mercator or custom)
- USDA COG: Check native CRS from file metadata
- Output CRS: EPSG:4326 (for cloud hosting and web mapping compatibility)

Resampling method: Bilinear interpolation (for continuous probability data)

## Quality Assurance

Before running the full pipeline:

1. **Verify data availability**:
   ```bash
   python -m cal_wildfire_risk check-data-sources
   ```

2. **Validate spatial alignment**:
   ```bash
   python -m cal_wildfire_risk validate-alignment
   ```

3. **Sample small test run**:
   ```bash
   python -m cal_wildfire_risk run --config config/defaults.yaml --sample-size 0.01
   ```

See `docs/troubleshooting.md` for common issues.

## Future Data Sources

Planned additions for future versions:
- LANDFIRE burn probability (currently not integrated)
- Helms et al. 2018 updated fire regime data
- County-specific fire models (CA Department of Forestry)
- Real-time fire perimeter data (FIRMS, InciWeb)

To propose new data sources, open an issue on the project repository.
