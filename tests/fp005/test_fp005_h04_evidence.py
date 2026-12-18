"""Source tests for H04 acceptance-matrix aggregation without acceptance issuance."""

import hashlib
import json
from pathlib import Path

import pytest
from fp005_h04_evidence import aggregate

ROOT = Path(__file__).resolve().parents[2]


def _write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def _manifest(tmp_path):
    source = ROOT / "scripts/fp005_h04_evidence.py"
    document = {
        "proposedPublication": [{
            "path": "scripts/fp005_h04_evidence.py",
            "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        }],
        "protectedPreservationBindings": [],
        "exclusions": [],
    }
    manifest = tmp_path / "candidate.json"
    _write(manifest, document)
    digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
    (tmp_path / "candidate.sha256").write_text(
        f"{digest}  candidate.json\n", encoding="ascii",
    )
    return manifest


def test_missing_evidence_is_never_pass_or_acceptance(tmp_path):
    manifest = _manifest(tmp_path)
    result = aggregate(
        candidate_manifest=manifest,
        output_dir=tmp_path / "out",
        evidence_dirs={
            "resume": tmp_path / "resume", "final": tmp_path / "final",
            "capacity": tmp_path / "capacity", "fp004": tmp_path / "fp004",
            "retained": tmp_path / "retained",
        },
    )
    assert result["status"] == "H04_ACCEPTANCE_MATRIX_GENERATED_PENDING_OWNER_ACCEPTANCE"
    assert result["formalAcceptanceIssued"] is False
    matrix = json.loads(Path(result["evidence"]).read_text("utf-8"))
    assert matrix["acceptanceMatrix"]["GateA"] == "BLOCKED"
    assert matrix["acceptanceMatrix"]["Production"] == "DISABLED"
    assert matrix["evidence"]["cleanInstall"]["status"] == "NOT_EXECUTED"
    assert matrix["evidence"]["fp004Preservation"]["status"] == "NOT_EXECUTED"
    criteria = {row["id"]: row for row in matrix["criteria"]}
    assert criteria["AUD-CAP-10"]["classification"] == "NOT_EXECUTED"
    assert criteria["CAP-19"]["classification"] == "NOT_EXECUTED"
    assert any(
        path.endswith("clean-install-results.json") for path in matrix["unresolved"]
    )


def test_valid_evidence_classifies_pass_but_never_issues_acceptance(tmp_path):
    manifest = _manifest(tmp_path)
    candidate_sha = hashlib.sha256(manifest.read_bytes()).hexdigest()
    final = tmp_path / "final"
    capacity = tmp_path / "capacity"
    fp004 = tmp_path / "fp004"
    retained = tmp_path / "retained"
    resume = tmp_path / "resume"
    _write(final / "clean-install-results.json", {
        "exitCode": 0, "candidateSha256": candidate_sha,
        "verification": {"verified": True, "ledger": ["fp005_008"]},
        "fixtureManifestAbsentAfter": True,
    })
    _write(final / "clean-install-evidence.json", {
        "candidateSha256": candidate_sha,
        "verification": {"verified": True},
    })
    _write(fp004 / "fp004-preservation-results.json", {
        "exitCode": 0, "candidateSha256": candidate_sha,
        "passedCountMatched": True, "expectedCount": 19,
        "testIdentities": [f"tests/fp004/test_persistence_contract.py::test_{i}"
                           for i in range(19)],
    })
    for name in (
        "historical-capacity-results.json",
        "capacity-migration-validation-results.json",
        "organization-capacity-results.json",
    ):
        _write(capacity / name, {"exitCode": 0, "candidateSha256": candidate_sha})
    _write(capacity / "capacity-migration-results.json", {
        "historicalPrefixPreserved": True, "candidateSha256": candidate_sha,
    })
    _write(retained / "retained-migration-results.json", {
        "candidateSha256": candidate_sha,
        "historicalPrefixPreserved": True, "ledgerAfter": ["fp005_008"],
    })
    _write(resume / "stage-a-results.json", {
        "exitCode": 0, "candidateSha256": candidate_sha,
        "status": "OWNER_STAGE_A_PASSED",
    })
    result = aggregate(
        candidate_manifest=manifest, output_dir=tmp_path / "out",
        evidence_dirs={
            "resume": resume, "final": final, "capacity": capacity,
            "fp004": fp004, "retained": retained,
        },
    )
    matrix = json.loads(Path(result["evidence"]).read_text("utf-8"))
    assert result["formalAcceptanceIssued"] is False
    assert matrix["evidence"]["fp004Preservation"]["status"] == "PASS"
    assert matrix["evidence"]["cleanInstall"]["status"] == "PASS"
    criteria = {row["id"]: row for row in matrix["criteria"]}
    assert criteria["AUD-CAP-12"]["classification"] == "PASS"
    assert criteria["CAP-19"]["classification"] == "PASS"
    assert matrix["acceptanceMatrix"]["GateA"] == "BLOCKED"


def test_candidate_mismatch_fails_closed(tmp_path):
    manifest = _manifest(tmp_path)
    (tmp_path / "candidate.sha256").write_text(
        "0" * 64 + "  candidate.json\n", encoding="ascii",
    )
    with pytest.raises(RuntimeError, match="CANDIDATE_DETACHED_SHA256_MISMATCH"):
        aggregate(
            candidate_manifest=manifest, output_dir=tmp_path / "out",
            evidence_dirs={
                "resume": tmp_path, "final": tmp_path, "capacity": tmp_path,
                "fp004": tmp_path, "retained": tmp_path,
            },
        )


def test_bootstrap_preflight_is_bound_prerequisite_evidence_not_acceptance(tmp_path):
    manifest = _manifest(tmp_path)
    candidate_sha = hashlib.sha256(manifest.read_bytes()).hexdigest()
    out = tmp_path / "out"
    _write(out / "bootstrap-preflight-results.json", {
        "exitCode": 0, "status": "H04_BOOTSTRAP_PREFLIGHT_PASS",
        "classification": "BOOTSTRAP_READY",
        "databaseDockerMigrationAccess": False,
        "operationalExecutionPerformed": False,
        "currentCandidateSha256": candidate_sha,
    })
    result = aggregate(
        candidate_manifest=manifest, output_dir=out,
        evidence_dirs={
            "resume": tmp_path / "empty", "final": tmp_path / "empty",
            "capacity": tmp_path / "empty", "fp004": tmp_path / "empty",
            "retained": tmp_path / "empty",
        },
    )
    matrix = json.loads(Path(result["evidence"]).read_text("utf-8"))
    assert result["formalAcceptanceIssued"] is False
    assert matrix["evidence"]["bootstrapPreflight"]["status"] == "PASS"
    criteria = {row["id"]: row for row in matrix["criteria"]}
    assert criteria["BOOTSTRAP-PREFLIGHT"]["classification"] == "PASS"
    assert matrix["acceptanceMatrix"]["GateA"] == "BLOCKED"
    assert matrix["acceptanceMatrix"]["Production"] == "DISABLED"
