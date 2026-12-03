"""Shared helpers for workflow YAML tests."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WF_DIR = ROOT / ".github" / "workflows"


def load(name):
    data = yaml.safe_load((WF_DIR / name).read_text(encoding="utf-8"))
    if True in data:  # YAML 1.1 reads `on:` as True
        data["on"] = data.pop(True)
    return data


def all_workflows():
    return sorted(p.name for p in WF_DIR.glob("*.yml"))
