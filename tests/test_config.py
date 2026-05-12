"""Tests for configuration module."""

import pytest
from pydantic import ValidationError

from cal_wildfire_risk.config import PipelineConfig, ProjectConfig, validate_config_dict


def test_project_config_valid():
    """Test valid project configuration."""
    config = ProjectConfig(name="test", state_fips="06")
    assert config.name == "test"
    assert config.state_fips == "06"
    assert config.target_crs == "EPSG:4326"


def test_project_config_invalid_fips():
    """Test invalid FIPS code."""
    with pytest.raises(ValidationError):
        ProjectConfig(name="test", state_fips="invalid")


def test_pipeline_config_valid():
    """Test valid pipeline configuration."""
    config = PipelineConfig(
        project=ProjectConfig(name="test", state_fips="06"),
    )
    assert config.project.name == "test"
    assert config.datasets.burn_probability  # Has default datasets


def test_validate_config_dict():
    """Test configuration dictionary validation."""
    config_dict = {
        "project": {
            "name": "test",
            "state_fips": "06",
        }
    }
    config = validate_config_dict(config_dict)
    assert isinstance(config, PipelineConfig)
