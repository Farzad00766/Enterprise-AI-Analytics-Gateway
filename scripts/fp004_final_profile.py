"""Explicit verified FP004 final-target profile; historical target is separate."""

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILES = {
    "fp004-final-v1": {
        "path": "infrastructure/database/development/fp004-final-lab.json",
        "sha256": "1e839f61b9016280adc50a78a21aa83d5fc9a0117616d9d77ee4de0e3b482385",
        "private": "fp004-final-eaag-final-fp004-20261217",
    },
}


def load_profile(name, root=ROOT, local_app_data=None):
    definition = PROFILES.get(name)
    if definition is None:
        raise RuntimeError("Reviewed FP004 target profile required")
    raw = (Path(root) / definition["path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != definition["sha256"]:
        raise RuntimeError("Reviewed FP004 final configuration required")
    config = json.loads(raw)
    if (
        not isinstance(config, dict) or config.get("productionAllowed") is not False
        or config.get("package") != "ENG-LAB-001-FP004-FINAL"
    ):
        raise RuntimeError("Reviewed FP004 final configuration required")
    base = Path(
        local_app_data if local_app_data is not None else os.environ["LOCALAPPDATA"]
    )
    return config, base / "Temp/opencode" / definition["private"]
