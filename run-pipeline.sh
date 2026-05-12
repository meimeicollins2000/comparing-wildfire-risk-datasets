#!/bin/bash
# Quick start script for running the pipeline

set -e

CONFIG="${1:-config/defaults.yaml}"

echo "California Wildfire Climate Risk Comparison"
echo "==========================================="
echo ""
echo "Config: $CONFIG"
echo ""

# Run validation
echo "Step 1: Validating configuration and data sources..."
python -m cal_wildfire_risk validate --config "$CONFIG"

# Run pipeline
echo ""
echo "Step 2: Running pipeline..."
python -m cal_wildfire_risk run --config "$CONFIG"

echo ""
echo "✓ Pipeline complete!"
echo ""
echo "Outputs:"
echo "  - Rasters: data/processed/rasters/"
echo "  - Buildings: data/processed/buildings/"
