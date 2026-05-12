"""Configuration schema validation using Pydantic."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProjectConfig(BaseModel):
    """Project-level configuration."""

    name: str = Field(..., description="Project name")
    description: Optional[str] = Field(None, description="Project description")
    state_abbrev: str = Field("CA", description="State abbreviation")
    state_fips: str = Field("06", description="State FIPS code")
    target_crs: str = Field("EPSG:4326", description="Target coordinate reference system")
    version: str = Field("1.0.0", description="Configuration schema version")

    @field_validator("state_fips")
    @classmethod
    def validate_fips(cls, v: str) -> str:
        if not v.isdigit() or len(v) != 2:
            raise ValueError("state_fips must be a 2-digit numeric string")
        return v


class CarbonPlanConfig(BaseModel):
    """CarbonPlan data source configuration."""

    bucket: str = Field("us-west-2.opendata.source.coop")
    prefix: str = Field(
        "carbonplan/carbonplan-ocr/output/fire-risk/tensor/production/v1.1.0/ocr.icechunk"
    )
    region: str = Field("us-west-2")
    anonymous: bool = Field(True)
    version: str = Field("v1.1.0")

    variables: dict[str, str] = Field(
        default_factory=lambda: {
            "bp_2011": "bp_2011",
            "bp_2011_riley": "bp_2011_riley",
            "crps_scott": "crps_scott",
        }
    )


class USDAConfig(BaseModel):
    """USDA data source configuration."""

    s3_uri: str = Field(
        "s3://us-west-2.opendata.source.coop/espm-288/espm-288-testing/BP_CA_cog.tif"
    )


class BoundariesConfig(BaseModel):
    """Administrative boundaries configuration."""

    source_url: str = Field(
        "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_state_500k.zip"
    )
    filter_field: str = Field("STUSPS")
    filter_value: str = Field("CA")


class BuildingsConfig(BaseModel):
    """Buildings data configuration."""

    s3_uri: str = Field(
        "s3://us-west-2.opendata.source.coop/carbonplan/carbonplan-ocr/output/fire-risk/vector/production/v1.1.0/geoparquet/buildings.parquet"
    )
    columns_to_keep: Optional[list[str]] = Field(None)


class BurnProbabilityDataset(BaseModel):
    """Definition of a burn probability dataset variant."""

    name: str = Field(..., description="Unique identifier for dataset")
    label: str = Field(..., description="Human-readable label")
    source: str = Field(..., description="Data source key (e.g., 'carbonplan', 'usda')")
    variable: Optional[str] = Field(None, description="Variable name in source")
    description: Optional[str] = Field(None)


class DatasetConfig(BaseModel):
    """Dataset configurations."""

    burn_probability: list[BurnProbabilityDataset] = Field(
        default_factory=lambda: [
            BurnProbabilityDataset(
                name="bp_2011",
                label="CarbonPlan (Wind-Adjusted)",
                source="carbonplan",
                variable="bp_2011",
                description="Wind-adjusted version of Riley et al.",
            ),
            BurnProbabilityDataset(
                name="bp_2011_riley",
                label="Riley et al. (Original)",
                source="carbonplan",
                variable="bp_2011_riley",
                description="Original Riley et al. burn probability",
            ),
            BurnProbabilityDataset(
                name="bp_usda",
                label="USDA/ESPM-288",
                source="usda",
                description="USDA energy-balance model",
            ),
        ]
    )


class ProcessingConfig(BaseModel):
    """Processing parameters."""

    nodata_value: int = Field(-9999)
    output_dtype: str = Field("float32")
    resampling_method: str = Field("bilinear")
    spatial_chunk_size: int = Field(1024)
    building_batch_size: int = Field(10000)
    verify_alignment: bool = Field(True)


class RasterOutputConfig(BaseModel):
    """Raster output configuration."""

    enabled: bool = Field(True)
    directory: str = Field("data/processed/rasters")
    format: str = Field("COG")
    compression: str = Field("deflate")


class BuildingsOutputConfig(BaseModel):
    """Buildings output configuration."""

    directory: str = Field("data/processed/buildings")
    format: str = Field("GeoParquet")
    partition_by: list[str] = Field(default_factory=lambda: ["state_fips", "county_fips"])
    filename_pattern: str = Field("buildings_ca_risk")


class OutputConfig(BaseModel):
    """Output configuration."""

    base_directory: str = Field("data/processed")
    rasters: RasterOutputConfig = Field(default_factory=RasterOutputConfig)
    buildings: BuildingsOutputConfig = Field(default_factory=BuildingsOutputConfig)


class DataConfig(BaseModel):
    """Data source configuration."""

    carbonplan: CarbonPlanConfig = Field(default_factory=CarbonPlanConfig)
    usda: USDAConfig = Field(default_factory=USDAConfig)
    buildings: BuildingsConfig = Field(default_factory=BuildingsConfig)
    boundaries: BoundariesConfig = Field(default_factory=BoundariesConfig)


class PipelineConfig(BaseModel):
    """Complete pipeline configuration."""

    model_config = ConfigDict(extra="forbid")

    project: ProjectConfig
    data_sources: DataConfig = Field(default_factory=DataConfig)
    datasets: DatasetConfig = Field(default_factory=DatasetConfig)
    processing: ProcessingConfig = Field(default_factory=ProcessingConfig)
    outputs: OutputConfig = Field(default_factory=OutputConfig)


def validate_config_dict(config_dict: dict[str, Any]) -> PipelineConfig:
    """
    Validate a configuration dictionary.

    Parameters
    ----------
    config_dict : dict
        Configuration dictionary (typically from YAML)

    Returns
    -------
    PipelineConfig
        Validated configuration

    Raises
    ------
    ValidationError
        If configuration is invalid
    """
    return PipelineConfig(**config_dict)
