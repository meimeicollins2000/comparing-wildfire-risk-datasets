"""Configuration file loading and parsing."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .schema import PipelineConfig, validate_config_dict


def load_config(config_path: Path | str) -> PipelineConfig:
    """
    Load and validate configuration from YAML file.

    Parameters
    ----------
    config_path : Path or str
        Path to configuration YAML file

    Returns
    -------
    PipelineConfig
        Validated configuration

    Raises
    ------
    FileNotFoundError
        If configuration file not found
    ValidationError
        If configuration is invalid
    """
    config_path = Path(config_path)

    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with config_path.open("r", encoding="utf-8") as f:
        config_dict = yaml.safe_load(f)

    if config_dict is None:
        raise ValueError("Configuration file is empty")

    return validate_config_dict(config_dict)


def save_config(config: PipelineConfig, output_path: Path | str) -> None:
    """
    Save configuration to YAML file.

    Parameters
    ----------
    config : PipelineConfig
        Configuration to save
    output_path : Path or str
        Path to save configuration to
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as f:
        yaml.dump(config.model_dump(), f, default_flow_style=False, sort_keys=False)


def repo_root_from_config(config_path: Path | str) -> Path:
    """
    Get repository root directory from config path.

    Parameters
    ----------
    config_path : Path or str
        Path to configuration file

    Returns
    -------
    Path
        Repository root (parent of config directory)
    """
    return Path(config_path).resolve().parents[1]


def resolve_path(config_path: Path | str, path_value: str) -> Path:
    """
    Resolve a path, making it absolute if relative.

    Parameters
    ----------
    config_path : Path or str
        Path to configuration file (for relative path resolution)
    path_value : str
        Path to resolve (absolute or relative to repo root)

    Returns
    -------
    Path
        Absolute path
    """
    path = Path(path_value)
    if path.is_absolute():
        return path
    return (repo_root_from_config(config_path) / path).resolve()


def ensure_dir(path: Path | str) -> Path:
    """
    Ensure directory exists, creating if necessary.

    Parameters
    ----------
    path : Path or str
        Directory path

    Returns
    -------
    Path
        The directory path
    """
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path
