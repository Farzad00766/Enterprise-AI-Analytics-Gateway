"""Pytest plugin applying an explicit approved FP005 isolated profile pre-collection."""

import importlib
import os

import fp005_bootstrap

fp005_bootstrap.bootstrap()
lab = importlib.import_module("fp005_development_lab")
profiles = importlib.import_module("fp005_final_profile")

PROFILE = os.environ.get("EAAG_ENG_LAB_PROFILE")
if PROFILE not in {"final-fp005-v1", "capacity-fp005-v1"}:
    raise RuntimeError("Explicit final or capacity FP005 profile env required")
profiles.apply_profile(lab, PROFILE)
