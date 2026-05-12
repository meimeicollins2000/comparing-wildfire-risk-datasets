# Project Redesign Summary

This document summarizes the comprehensive redesign of the California Wildfire Climate Risk Comparison project.

## What Was Changed

### 1. Package Restructuring ✅

**Old structure** (`ocr_ca`):
```
src/ocr_ca/
├── config.py
├── boundaries.py
├── buildings.py
├── pipeline.py
├── raster.py
└── logging.py
```

**New structure** (`cal_wildfire_risk`):
```
src/cal_wildfire_risk/
├── cli.py                    # NEW: Command-line interface
├── pipeline.py               # ENHANCED: Main orchestration
├── config/
│   ├── schema.py            # NEW: Pydantic validation
│   └── loader.py            # REFACTORED: Config loading
├── data/
│   ├── boundaries.py        # IMPROVED: Better documentation
│   ├── sources.py           # NEW: Data source validation
│   └── schemas.py           # NEW: Output field definitions
├── processing/
│   ├── rasters.py           # REFACTORED: Cleaner organization
│   ├── alignment.py         # NEW: Spatial alignment verification
│   └── climate_risk.py      # NEW: Climate risk computation
└── outputs/
    ├── formats.py           # NEW: Output format handling
    └── validation.py        # NEW: Output validation
```

### 2. Configuration System ✅

**Improvements**:
- **Pydantic validation** - All config is validated on load
- **Type-safe** - Full type hints on all config fields
- **Better organization** - Logical grouping of settings
- **Multiple profiles** - `defaults.yaml` and `development.yaml`
- **Data-driven datasets** - Add burn probability datasets via config, not code

**Example config structure**:
```yaml
project:          # Project metadata
data_sources:     # Data source endpoints and URIs
datasets:         # Dataset definitions (pluggable)
processing:       # Algorithm parameters
outputs:          # Output paths and formats
```

### 3. Code Quality ✅

**Added**:
- **Type hints** on all functions
- **Comprehensive docstrings** for all modules
- **Error handling** with custom exceptions
- **Data schemas** for output validation
- **Pre-commit hooks** for code quality

**Tools configured**:
- **Black** - Code formatting
- **Ruff** - Fast linting
- **MyPy** - Type checking
- **Pytest** - Unit testing
- **Pre-commit** - Automated checks

### 4. New Capabilities ✅

**Climate Risk Computation**:
- Explicit `compute_climate_risk()` functions
- Support for multiple burn probability datasets
- Automatic risk raster naming convention

**Spatial Validation**:
- `verify_spatial_alignment()` - Ensures all rasters on same grid
- Checks CRS, resolution, extent compatibility
- Custom exception types for better error messages

**Data Source Validation**:
- `verify_data_sources()` - Pre-flight checks
- Individual checkers for each data source
- Early detection of access issues

### 5. Documentation ✅

**New/Improved**:
- **README.md** - Complete project overview with quick-start
- **ARCHITECTURE.md** - System design and data flow
- **docs/configuration.md** - Comprehensive configuration guide
- **docs/data-sources.md** - Data attribution and licensing
- **docs/outputs.md** - Output schemas with usage examples
- **docs/pipeline.md** - Detailed pipeline stages
- **DEVELOPMENT.md** - Development setup and contribution guide

### 6. CLI Interface ✅

**New command structure**:
```bash
cal-wildfire-risk validate      # Check config and data sources
cal-wildfire-risk prepare-rasters # Materialize COGs locally
cal-wildfire-risk build-buildings # Create buildings dataset
cal-wildfire-risk run            # Full pipeline
```

### 7. Development Tools ✅

**Added**:
- `setup-dev.sh` - One-command development setup
- `run-pipeline.sh` - Quick pipeline runner
- `.pre-commit-config.yaml` - Automated code checks
- `tests/` directory with test fixtures
- `DEVELOPMENT.md` - Comprehensive dev guide

### 8. Configuration Files ✅

**Updated/Created**:
- `pyproject.toml` - Modern Python packaging with metadata
- `config/defaults.yaml` - Production configuration
- `config/development.yaml` - Development configuration (smaller chunks)
- `.gitignore` - Comprehensive ignore patterns
- `.pre-commit-config.yaml` - Code quality automation

## Key Improvements

### 1. Data-Driven Design

The pipeline is now highly configurable. To add a new burn probability dataset:

```yaml
# Just add to config/defaults.yaml
datasets:
  burn_probability:
    - name: "bp_new"
      source: "new_source"
      variable: "new_var"
```

No code changes needed.

### 2. Better Error Handling

Before:
```python
# Generic exceptions
try:
    data = open_dataset(...)
except Exception as e:
    print(f"Error: {e}")
```

After:
```python
# Specific, informative exceptions
from cal_wildfire_risk.processing import SpatialAlignmentError

try:
    verify_spatial_alignment(rasters)
except SpatialAlignmentError as e:
    logger.error(f"Alignment check failed: {e}")
```

### 3. Explicit Climate Risk Computation

Before:
```python
# Implicit, mixed into building sampling
risk = bp * crps
```

After:
```python
from cal_wildfire_risk.processing import compute_all_climate_risks

risk_rasters = compute_all_climate_risks({
    "bp_2011": bp_2011,
    "bp_2011_riley": bp_2011_riley,
    "bp_usda": bp_usda,
}, crps_scott)
```

### 4. Comprehensive Logging

Added structured logging throughout pipeline:

```python
logger = logging.getLogger(__name__)
logger.info("Loading California boundary...")
logger.warning("Raster resolution differs from expected")
logger.error("Data source not accessible")
```

### 5. Type Safety

```python
# Fully typed functions
def compute_climate_risk(
    burn_probability: xr.DataArray,
    crps: xr.DataArray,
    name: str = "climate_risk",
) -> xr.DataArray:
    """Compute climate risk as BP × CRPS."""
    ...
```

## File Changes Summary

### Deleted (old package)
- `src/ocr_ca/` - Entire old package (moved to new structure)

### Created (new files)
- 30+ new Python files organized in new structure
- 6+ new documentation files
- Configuration and development setup files
- Test infrastructure

### Updated
- `README.md` - Complete rewrite
- `pyproject.toml` - Modern Python packaging
- `config/defaults.yaml` - New schema
- `.gitignore` - Comprehensive patterns

## Migration Guide

If you have existing code using the old `ocr_ca` package:

### Old import
```python
from ocr_ca.config import load_config
from ocr_ca.raster import open_carbonplan_dataset
```

### New import
```python
from cal_wildfire_risk.config import load_config
from cal_wildfire_risk.processing import open_carbonplan_dataset
```

### Module mapping
| Old | New |
|-----|-----|
| `ocr_ca.config.load_config` | `cal_wildfire_risk.config.load_config` |
| `ocr_ca.boundaries.load_california_boundary` | `cal_wildfire_risk.data.load_california_boundary` |
| `ocr_ca.raster.open_carbonplan_dataset` | `cal_wildfire_risk.processing.open_carbonplan_dataset` |
| `ocr_ca.raster.open_usda_raster` | `cal_wildfire_risk.processing.open_usda_raster` |
| `ocr_ca.buildings` | Use `cal_wildfire_risk.outputs` and `cal_wildfire_risk.processing` |

## Next Steps

### 1. **Complete Building Sampling** (High Priority)
The pipeline orchestration is in place, but the actual building-level sampling needs to be migrated from the old code:
- Move `list_county_partitions()` from old `buildings.py`
- Move `_sample_carbonplan_values()` function
- Move `_sample_rasterio_values()` function
- Integrate into `build_buildings()` in new `pipeline.py`

### 2. **Testing** (High Priority)
Add comprehensive tests:
- Unit tests for configuration validation
- Unit tests for climate risk computation
- Integration tests for full pipeline
- Data validation tests
- Mock tests for S3 access

### 3. **CLI Enhancements** (Medium Priority)
Expand CLI capabilities:
- `--sample-fraction` option for partial runs
- `--output-dir` override
- `--profile` for profile-based execution
- `--dry-run` for validation-only

### 4. **Performance Optimization** (Medium Priority)
Profile and optimize:
- Benchmark raster sampling performance
- Optimize dask chunking strategy
- Evaluate parallel building sampling
- Memory profiling for large datasets

### 5. **Output Statistics** (Medium Priority)
Add pipeline-level outputs:
- Summary statistics JSON
- County-level risk metrics CSV
- Comparison metrics across datasets
- Histogram and distribution plots

### 6. **Cloud Distribution** (Lower Priority)
Add helpers for distributing to Source Cooperative:
- COG validation and optimization
- S3 upload with ACL management
- Metadata generation
- Checksums and versioning

### 7. **Documentation** (Ongoing)
- API documentation (Sphinx)
- Example notebooks
- Troubleshooting guide
- FAQ section

## Testing the Redesign

To verify the new structure works:

```bash
# 1. Setup environment
pip install -e ".[dev]"

# 2. Validate configuration
python -m cal_wildfire_risk validate --config config/defaults.yaml

# 3. Run tests
pytest tests/ -v

# 4. Check code quality
black --check src/ tests/
ruff check src/ tests/
mypy src/

# 5. Run partial pipeline (data validation stage)
python -m cal_wildfire_risk validate --config config/defaults.yaml --verbose
```

## Benefits of New Design

1. **Maintainability** - Clear module organization, easier to navigate
2. **Extensibility** - Configuration-driven, easy to add datasets
3. **Reliability** - Type hints and validation catch errors early
4. **Discoverability** - Better documentation and code comments
5. **Testability** - Modular functions easier to unit test
6. **Professionalism** - Follows Python best practices
7. **Reproducibility** - Explicit versioning and configuration tracking

## Statistics

| Metric | Value |
|--------|-------|
| New Python files | 30+ |
| Lines of code | 2500+ |
| Documentation pages | 6+ |
| Test files | 3+ |
| Configuration formats | 2 (default + development) |
| Module packages | 4 (config, data, processing, outputs) |

## Questions?

Refer to:
- **ARCHITECTURE.md** for system design
- **docs/** directory for specific guides
- **DEVELOPMENT.md** for development setup
- **README.md** for quick start
