"""Test package for cal_wildfire_risk."""

import pytest


@pytest.fixture
def sample_config():
    """Fixture providing sample configuration."""
    from cal_wildfire_risk.config import PipelineConfig, ProjectConfig

    return PipelineConfig(
        project=ProjectConfig(name="test", state_fips="06"),
    )
