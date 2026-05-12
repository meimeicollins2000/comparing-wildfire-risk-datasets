#!/bin/bash
# Setup development environment

set -e

echo "Setting up development environment..."

# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Upgrade pip
pip install --upgrade pip setuptools wheel

# Install package in development mode with dev dependencies
pip install -e ".[dev]"

# Setup pre-commit hooks
pre-commit install

echo "✓ Development environment ready"
echo ""
echo "To activate environment, run:"
echo "  source .venv/bin/activate"
echo ""
echo "To run tests:"
echo "  pytest tests/"
echo ""
echo "To run the pipeline:"
echo "  python -m cal_wildfire_risk run --config config/defaults.yaml"
