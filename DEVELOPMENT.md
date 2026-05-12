# Development Setup Guide

This document describes how to set up the development environment for contributing to the California Wildfire Climate Risk Comparison project.

## Prerequisites

- Python 3.10 or later
- Git
- ~5 GB disk space (for virtual environment and test data)

## Initial Setup

### 1. Clone Repository

```bash
git clone https://github.com/yourusername/cal-wildfire-risk.git
cd cal-wildfire-risk
```

### 2. Create Virtual Environment

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
```

### 3. Install Dependencies

```bash
# Basic installation
pip install -e .

# With development tools
pip install -e ".[dev]"
```

### 4. Setup Pre-commit Hooks (optional but recommended)

```bash
pip install pre-commit
pre-commit install
```

Or use the convenience script:

```bash
bash setup-dev.sh
```

## Running Tests

```bash
# Run all tests
pytest tests/

# Run with coverage
pytest tests/ --cov=src/cal_wildfire_risk

# Run specific test file
pytest tests/test_config.py

# Run with verbose output
pytest tests/ -v
```

## Code Quality

### Formatting (Black)

```bash
black src/ tests/
```

### Linting (Ruff)

```bash
ruff check src/ tests/
ruff check src/ tests/ --fix  # Auto-fix issues
```

### Type Checking (MyPy)

```bash
mypy src/cal_wildfire_risk
```

### All checks together

```bash
# Run in sequence
black src/ tests/ && ruff check src/ tests/ && mypy src/
```

## Running the Pipeline

### Quick start with defaults

```bash
python -m cal_wildfire_risk run --config config/defaults.yaml
```

### Step-by-step execution

```bash
# 1. Validate configuration and data sources
python -m cal_wildfire_risk validate --config config/defaults.yaml

# 2. Prepare rasters (optional - materialize as COGs)
python -m cal_wildfire_risk prepare-rasters --config config/defaults.yaml

# 3. Build buildings dataset
python -m cal_wildfire_risk build-buildings --config config/defaults.yaml
```

### With development config (smaller chunks)

```bash
python -m cal_wildfire_risk run --config config/development.yaml
```

## Project Structure

```
.
├── README.md                        # Project overview
├── ARCHITECTURE.md                  # System design
├── pyproject.toml                   # Package configuration
├── setup-dev.sh                     # Development setup script
├── run-pipeline.sh                  # Quick pipeline script
├── .pre-commit-config.yaml          # Pre-commit hooks
├── .gitignore
├── config/
│   ├── defaults.yaml               # Default configuration
│   └── development.yaml            # Development configuration
├── docs/
│   ├── configuration.md            # Configuration guide
│   ├── data-sources.md            # Data attribution
│   ├── outputs.md                 # Output schemas
│   └── pipeline.md                # Pipeline stages
├── src/cal_wildfire_risk/
│   ├── __init__.py
│   ├── cli.py                     # CLI interface
│   ├── pipeline.py                # Main pipeline
│   ├── config/
│   │   ├── __init__.py
│   │   ├── schema.py              # Pydantic schemas
│   │   └── loader.py              # Config loading
│   ├── data/
│   │   ├── __init__.py
│   │   ├── boundaries.py          # CA boundary utilities
│   │   ├── sources.py             # Data source validation
│   │   └── schemas.py             # Output schemas
│   ├── processing/
│   │   ├── __init__.py
│   │   ├── rasters.py             # Raster operations
│   │   ├── alignment.py           # Spatial alignment
│   │   └── climate_risk.py        # Risk computation
│   └── outputs/
│       ├── __init__.py
│       ├── formats.py             # Output formats
│       └── validation.py          # Output validation
└── tests/
    ├── __init__.py
    ├── test_config.py
    └── ...
```

## Common Tasks

### Add a new burn probability dataset

1. Update `config/defaults.yaml`:
```yaml
datasets:
  burn_probability:
    - name: "bp_new"
      label: "New Dataset"
      source: "new_source"
      variable: "variable_name"
```

2. Add data source configuration:
```yaml
data_sources:
  new_source:
    s3_uri: "s3://bucket/path/to/data.tif"
```

3. No code changes needed - configuration is data-driven

## Contributing Guidelines

1. **Fork and branch**: Create a feature branch for your work
2. **Code style**: Follow PEP 8, use Black formatting
3. **Type hints**: Add type hints to new functions
4. **Tests**: Add tests for new functionality
5. **Documentation**: Update docs if behavior changes
6. **Commit messages**: Write clear, descriptive commit messages

## Resources

- [xarray documentation](https://docs.xarray.dev/)
- [rasterio documentation](https://rasterio.readthedocs.io/)
- [geopandas documentation](https://geopandas.org/)
- [CarbonPlan data access](https://docs.carbonplan.org/ocr/en/latest/access-data.html)
- [Pydantic validation](https://docs.pydantic.dev/latest/)
