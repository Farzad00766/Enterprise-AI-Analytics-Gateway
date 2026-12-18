"""Explicit verified ENG-LAB profile abstraction; retained default is unchanged."""

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILE_DEFINITIONS = {
    "retained-fp005-v1": {
        "path": "infrastructure/database/development/fp005-lab.json",
        "sha256": "b308f96576a6f8b3bfcaaa1bc50e9e14d2522c60e7cb8a7978740e1b2707ad62",
        "private": "eaag-englab-fp005-s06",
    },
    "final-fp005-v1": {
        "path": "infrastructure/database/development/fp005-final-lab.json",
        "sha256": "d21ec96c74beb75d0d54f0d59f6d407fccd063543581efd916199f12286649d3",
        "private": "eaag-final-fp005-20261217",
    },
    "capacity-fp005-v1": {
        "path": "infrastructure/database/development/fp005-capacity-lab.json",
        "sha256": "0b0212f4d85b3791af61010c7e183b0995654cada26f41c0ff430258f5941828",
        "private": "eaag-capacity-fp005-20261217",
    },
}


def load_profile(name, root=ROOT, local_app_data=None):
    definition = PROFILE_DEFINITIONS.get(name)
    if definition is None:
        raise RuntimeError("Reviewed ENG-LAB profile required")
    config_bytes = (Path(root) / definition["path"]).read_bytes()
    if hashlib.sha256(config_bytes).hexdigest() != definition["sha256"]:
        raise RuntimeError("Reviewed development-only lab configuration required")
    config = json.loads(config_bytes)
    if (
        not isinstance(config, dict) or config.get("productionAllowed") is not False
        or config.get("package") not in {
            "ENG-LAB-001", "ENG-LAB-001-FINAL", "ENG-LAB-001-CAPACITY",
        }
    ):
        raise RuntimeError("Reviewed development-only lab configuration required")
    base = Path(
        local_app_data if local_app_data is not None else os.environ["LOCALAPPDATA"]
    )
    private = base / "Temp/opencode" / definition["private"]
    return config, private


def apply_profile(lab_module, name, root=ROOT, local_app_data=None):
    config, private = load_profile(name, root=root, local_app_data=local_app_data)
    lab_module.PROFILE = name
    lab_module.CONFIG = config
    lab_module.PRIVATE = private
    lab_module.STATE = private / "lab.json"
    return config, private
