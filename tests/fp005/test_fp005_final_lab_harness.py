"""Source tests for explicit final/capacity FP005 profiles and target isolation."""

from pathlib import Path

import pytest
from fp005_final_profile import load_profile

ROOT = Path(__file__).resolve().parents[2]


def test_retained_default_profile_is_preserved(tmp_path):
    config, private = load_profile(
        "retained-fp005-v1", root=ROOT, local_app_data=tmp_path,
    )
    assert config["container"] == "eaag-englab-fp005-s06-20261217"
    assert config["volume"] == "eaag-englab-fp005-s06-20261217-data"
    assert config["port"] == 55485
    assert config["database"] == "eaag_fp005_controlled"
    assert config["marker"] == "eaag-fp005-controlled-synthetic-only-v1"
    assert config["productionAllowed"] is False
    assert private.name == "eaag-englab-fp005-s06"


def test_final_and_capacity_profiles_are_distinct_and_unverified_cluster_absent(tmp_path):
    retained, retained_private = load_profile(
        "retained-fp005-v1", root=ROOT, local_app_data=tmp_path,
    )
    final, final_private = load_profile(
        "final-fp005-v1", root=ROOT, local_app_data=tmp_path,
    )
    capacity, capacity_private = load_profile(
        "capacity-fp005-v1", root=ROOT, local_app_data=tmp_path,
    )
    for key in ("container", "volume", "ownerLabel", "port", "database", "marker",
                "provisioner", "package", "purpose"):
        assert final[key] != retained[key]
        assert capacity[key] != retained[key]
        assert capacity[key] != final[key]
    assert final["container"] == "eaag-final-fp005-20261217"
    assert final["volume"] == "eaag-final-fp005-20261217-data"
    assert final["ownerLabel"] == "eaag.final.fp005.20261217"
    assert final["port"] == 55486
    assert final["database"] == "eaag_fp005_final_controlled"
    assert final["marker"] == "eaag-fp005-final-controlled-synthetic-only-v1"
    assert final["provisioner"] == "fp005_final_provisioner"
    assert final["productionAllowed"] is False
    assert capacity["port"] == 55488
    assert capacity["database"] == "eaag_fp005_capacity_controlled"
    assert capacity["marker"] == "eaag-fp005-capacity-controlled-synthetic-only-v1"
    assert capacity["provisioner"] == "fp005_capacity_provisioner"
    assert capacity["productionAllowed"] is False
    assert final_private != retained_private and capacity_private != final_private
    for config_name in ("fp005-final-lab.json", "fp005-capacity-lab.json"):
        assert "7720300443366457382" not in (
            ROOT / "infrastructure/database/development" / config_name
        ).read_text("utf-8")


def test_unknown_profile_and_wrong_config_hash_fail_closed(tmp_path):
    with pytest.raises(RuntimeError, match="Reviewed ENG-LAB profile required"):
        load_profile("arbitrary-target", root=ROOT, local_app_data=tmp_path)
    tampered = tmp_path / "repo"
    config_path = tampered / "infrastructure/database/development/fp005-final-lab.json"
    config_path.parent.mkdir(parents=True)
    config_path.write_text("{}", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Reviewed development-only lab configuration"):
        load_profile("final-fp005-v1", root=tampered, local_app_data=tmp_path)


def test_final_harness_pins_profile_tokens_and_uses_verified_adapter():
    source = (ROOT / "scripts/fp005_final_lab.py").read_text("utf-8")
    assert 'profiles.apply_profile(lab, "final-fp005-v1")' in source
    assert 'os.environ["EAAG_ENG_LAB_PROFILE"]' not in source
    for token in (
        "CREATE-FINAL-FP005-LAB-001", "INITIALIZE-FINAL-FP005-LAB-001",
        "MIGRATE-FINAL-FP005-LAB-001", "ADVANCE-FINAL-FP005-LAB-001",
        "PRESERVE-FINAL-FP005-EVIDENCE-001", "RUN-FINAL-FP005-LAB-TESTS-001",
        "DESTROY-FINAL-FP005-LAB-001",
    ):
        assert token in source
    assert "noqa" not in source
    assert "7720300443366457382" in source
    assert "HISTORICAL_FP005_WRAPPER_TARGET_PINNING_REQUIRES_OWNER_DECISION" not in source
    assert "adapter.apply_chain(" in source
    assert "fp005_008" in source
    retained = (ROOT / "scripts/fp005_development_lab.py").read_text("utf-8")
    assert "eaag-englab-fp005-s06" in retained
    assert "final-fp005-v1" not in retained
    adapter_source = (ROOT / "scripts/fp005_migration_adapter.py").read_text("utf-8")
    assert "7daa017e1512fc23766aab0e2000655c30ffcba1c6db47730e2a227622d10ddb" in (
        adapter_source
    )
    assert "2f24940bd58489e226b9fcdb6bef793820908ef87d4753951be64538c83c0e41" in (
        adapter_source
    )
    assert "monkeypatch" not in adapter_source.lower()
