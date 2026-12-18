"""Source tests for H03 evidence aggregation without acceptance issuance."""

import hashlib
import json
from pathlib import Path

import pytest
from fp005_h03_evidence import aggregate

ROOT = Path(__file__).resolve().parents[2]


def test_aggregate_separates_reused_new_evidence_and_never_accepts(tmp_path):
    manifest = tmp_path / "candidate.json"
    source = ROOT / "scripts/fp005_h03_evidence.py"
    document = {
        "proposedPublication": [
            {"path": "scripts/fp005_h03_evidence.py",
             "sha256": hashlib.sha256(source.read_bytes()).hexdigest()},
        ],
    }
    manifest.write_text(json.dumps(document), encoding="utf-8")
    sha = hashlib.sha256(manifest.read_bytes()).hexdigest()
    (tmp_path / "candidate.sha256").write_text(f"{sha}  candidate.json\n", encoding="ascii")
    resume = tmp_path / "resume"
    final = tmp_path / "final"
    resume.mkdir()
    final.mkdir()
    (resume / "resume-plan-results.json").write_text(
        json.dumps({"status": "RESUME_PROPOSAL_READY_FOR_OWNER_APPROVAL"}), encoding="utf-8",
    )
    (resume / "stage-resume-results.json").write_text(
        json.dumps({"status": "OWNER_RESUME_TOOLING_EQUIVALENCE_PASSED_NOT_S06_ACCEPTANCE",
                    "currentCandidateSha256": sha}), encoding="utf-8",
    )
    result = aggregate(
        candidate_manifest=manifest, output_dir=tmp_path / "out",
        evidence_dirs={"resume": resume, "final": final},
    )
    assert result["status"] == "EVIDENCE_AGGREGATED_PENDING_OWNER_ACCEPTANCE"
    assert result["formalAcceptanceIssued"] is False
    matrix = json.loads(Path(result["evidence"]).read_text("utf-8"))
    assert matrix["evidence"]["resumeResult"]["present"] is True
    assert matrix["evidence"]["cleanInstall"]["present"] is False
    assert "MISSING_EVIDENCE:cleanInstall" in matrix["unresolved"]
    assert matrix["acceptanceMatrix"]["GateA"] == "BLOCKED"
    assert matrix["acceptanceMatrix"]["Production"] == "DISABLED"


def test_aggregate_rejects_candidate_hash_mismatch(tmp_path):
    manifest = tmp_path / "candidate.json"
    manifest.write_text("{}\n", encoding="utf-8")
    (tmp_path / "candidate.sha256").write_text("0" * 64 + "  candidate.json\n",
                                               encoding="ascii")
    with pytest.raises(RuntimeError, match="CANDIDATE_DETACHED_SHA256_MISMATCH"):
        aggregate(
            candidate_manifest=manifest, output_dir=tmp_path / "out",
            evidence_dirs={"resume": tmp_path, "final": tmp_path},
        )
