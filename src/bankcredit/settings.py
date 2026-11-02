"""Paths and YAML settings."""
from __future__ import annotations

import os
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = Path(os.environ.get("BANKCREDIT_CONFIG_DIR", PROJECT_ROOT / "config"))
SNAPSHOT_DIR = Path(os.environ.get("BANKCREDIT_SNAPSHOT_DIR", PROJECT_ROOT / "snapshot"))
OUTPUT_DIR = Path(os.environ.get("BANKCREDIT_OUTPUT_DIR", PROJECT_ROOT / "outputs"))


def load(name: str, config_dir: Path = CONFIG_DIR) -> dict:
    return yaml.safe_load((Path(config_dir) / name).read_text(encoding="utf-8"))
