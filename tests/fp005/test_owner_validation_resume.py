"""Source tests for evidence-bound resume planning and approval contract."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest
from fp005_validation_resume import (
    EXPECTED_CLUSTER,
    ResumeContractError,
    compute_delta,
    proposed_resume_plan,
    verify_plan_approval,
    verify_prior_evidence,
)

SNAPSHOT = {"eventsCount": 10, "maxSequence": 10, "eventsSha256": "a" * 64,
            "outboxCount": 10, "outboxSha256": "b" * 64}
LAB = {"clusterId": EXPECTED_CLUSTER, "ledger": ["fp005_007"]}


def _child(label, stdout, **extra):
    return {"label": label, "exitCode": 0, "stdout": stdout, "stderr": "", **extra}


def _security_evidence(prior):
    children = [
        _child(label, stdout, candidateSha256=prior,
               fixtureManifestBefore=False, fixtureManifestAfter=False,
               auditBaselinePreserved=True, auditPreservationErrorType=None,
               labBefore=deepcopy(LAB), labAfter=deepcopy(LAB), auditAfter=deepcopy(SNAPSHOT))
        for label, stdout in (
            ("focused-security-suite", "20 passed"),
            ("engineering-lab-repeat-1", "42 passed"),
            ("engineering-lab-repeat-2", "42 passed"),
        )
    ]
    return {
        "stage": "SECURITY", "candidateSha256": prior, "productionAllowed": False,
        "formalS07S08Acceptance": False,
        "status": "OWNER_SECURITY_AND_RETAINED_LAB_REPEATABILITY_PASSED",
        "labBefore": deepcopy(LAB), "labAfter": deepcopy(LAB), "fixtureManifestBefore": False,
        "fixtureManifestAfter": False, "auditBaseline": deepcopy(SNAPSHOT),
        "auditAfter": deepcopy(SNAPSHOT), "newResults": children,
    }


def _stage_a_evidence(prior):
    children = [
        _child(label, stdout)
        for label, stdout in (
            ("focused-source-migration-and-contract", "137 passed"),
            ("focused-postgresql-capability", "22 passed"),
            ("actual-lab-repair-and-negative-controls", "42 passed"),
        )
    ]
    return {
        "stage": "A", "candidateSha256": prior, "productionAllowed": False,
        "formalS07S08Acceptance": False, "status": "OWNER_STAGE_A_PASSED",
        "explicitExpectedLedger": "fp005_007",
        "labBefore": deepcopy(LAB), "labAfter": deepcopy(LAB),
        "fixtureManifestBefore": False, "fixtureManifestAfter": False,
        "auditBaseline": deepcopy(SNAPSHOT), "auditAfter": deepcopy(SNAPSHOT),
        "newResults": children,
    }


def _write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(value, bytes):
        path.write_bytes(value)
    else:
        path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _manifest(root, rows):
    proposed = []
    for path, content in rows.items():
        digest = _write(root / path, content)
        proposed.append({"path": path, "sha256": digest})
    protected = [
        {"path": "protected-source", "sha256": _write(root / "protected-source", b"p")},
    ]
    exclusions = [
        {"path": "excluded-source", "sha256": _write(root / "excluded-source", b"e")},
    ]
    return {
        "validationEvidenceContract": {
            "retainedLedger": "fp005_007", "focusedSourcePassedCount": 137,
        },
        "proposedPublication": proposed,
        "protectedPreservationBindings": protected,
        "exclusions": exclusions,
        "selfBindingExceptions": [
            "docs/fp005-publication-candidate.json",
            "docs/fp005-publication-candidate.sha256",
        ],
    }


def _evidence_pair(tmp_path, prior):
    security = tmp_path / "security.json"
    stage_a = tmp_path / "stage-a.json"
    _write(security, _security_evidence(prior))
    _write(stage_a, _stage_a_evidence(prior))
    return [security, stage_a]


def _candidate(tmp_path, prior_rows, current_rows):
    root = tmp_path / "repo"
    root.mkdir()
    prior_path = tmp_path / "prior.json"
    prior_path.write_text(
        json.dumps(_manifest(root, prior_rows), indent=2) + "\n", encoding="utf-8",
    )
    prior_sha = hashlib.sha256(prior_path.read_bytes()).hexdigest()
    current_path = tmp_path / "current.json"
    current_path.write_text(
        json.dumps(_manifest(root, current_rows), indent=2) + "\n", encoding="utf-8",
    )
    current_sha = hashlib.sha256(current_path.read_bytes()).hexdigest()
    (tmp_path / "current.sha256").write_text(
        f"{current_sha}  current.json\n", encoding="ascii",
    )
    return root, prior_path, prior_sha, current_path, current_sha


def test_tooling_only_plan_binds_evidence_approval_and_gates(tmp_path):
    rows_prior = {
        "scripts/fp005_owner_validation.py": b"old",
        "docs/fp005-s06-old-evidence.json": b"old-doc",
        "tests/fp005/test_owner_validation_foundation.py": b"old-test",
    }
    rows_current = {
        "scripts/fp005_owner_validation.py": b"new",
        "docs/fp005-s06-old-evidence.json": b"old-doc",
        "docs/fp005-s06-new-evidence.json": b"new-doc",
        "tests/fp005/test_owner_validation_foundation.py": b"new-test",
    }
    root, prior_path, prior_sha, current_path, _ = _candidate(
        tmp_path, rows_prior, rows_current,
    )
    evidence = _evidence_pair(tmp_path, prior_sha)
    plan = proposed_resume_plan(
        prior_manifest_path=prior_path, prior_sha256=prior_sha,
        current_manifest_path=current_path, prior_evidence_paths=evidence, root=root,
    )
    assert plan["status"] == "RESUME_PROPOSAL_READY_FOR_OWNER_APPROVAL"
    assert plan["requiresOwnerApproval"] is True
    assert plan["formalAcceptanceEligible"] is False
    assert plan["reusedPriorStages"] == [
        "SECURITY", "STAGE_A_POSTGRESQL_CAPABILITY_AND_FULL_LAB",
    ]
    expected = {
        "foundation", "pip-check", "migration-graph", "source-integrity",
        "focused-source", "ruff-all-candidate-python", "architecture",
        "offline-regression",
    }
    assert expected <= set(plan["newExecutions"])
    assert len(plan["reusedEvidence"]) == 2
    assert len(plan["planSha256"]) == 64
    assert verify_plan_approval(plan, plan, plan["planSha256"]) is True
    with pytest.raises(ResumeContractError, match="OWNER_PLAN_APPROVAL_MISMATCH"):
        verify_plan_approval(plan, plan, "0" * 64)
    bad = json.loads(Path(evidence[0]).read_text("utf-8"))
    bad["newResults"][0]["stdout"] = "19 passed"
    _write(evidence[0], bad)
    with pytest.raises(ResumeContractError, match="SECURITY_GATE_EVIDENCE_INVALID"):
        proposed_resume_plan(
            prior_manifest_path=prior_path, prior_sha256=prior_sha,
            current_manifest_path=current_path, prior_evidence_paths=evidence, root=root,
        )


def test_product_migration_dependency_or_removed_change_fails_closed():
    prior = {
        "proposedPublication": [
            {"path": "packages/persistence/src/eaag_persistence/runtime.py",
             "sha256": "a" * 64},
            {"path": "infrastructure/database/migrations/versions/fp005_007.sql",
             "sha256": "b" * 64},
            {"path": "pyproject.toml", "sha256": "c" * 64},
            {"path": "packages/persistence/src/eaag_persistence/platform_history.py",
             "sha256": "d" * 64},
            {"path": "infrastructure/database/migrations/versions/"
                     "fp005_008_platform_audit_capacity.sql",
             "sha256": "e" * 64},
        ],
        "protectedPreservationBindings": [],
        "exclusions": [],
        "selfBindingExceptions": [
            "docs/fp005-publication-candidate.json",
            "docs/fp005-publication-candidate.sha256",
        ],
    }
    for changed in (
        {"packages/persistence/src/eaag_persistence/runtime.py": "x" * 64},
        {"infrastructure/database/migrations/versions/fp005_007.sql": "x" * 64},
        {"pyproject.toml": "x" * 64},
        {"packages/persistence/src/eaag_persistence/platform_history.py": "x" * 64},
        {"infrastructure/database/migrations/versions/"
         "fp005_008_platform_audit_capacity.sql": "x" * 64},
    ):
        current = json.loads(json.dumps(prior))
        for row in current["proposedPublication"]:
            if row["path"] in changed:
                row["sha256"] = changed[row["path"]]
        assert compute_delta(prior, current)["allowsToolingResume"] is False
    removed = json.loads(json.dumps(prior))
    removed["proposedPublication"] = removed["proposedPublication"][1:]
    delta = compute_delta(prior, removed)
    assert delta["allowsToolingResume"] is False
    assert delta["removed"][0]["path"].endswith("runtime.py")


def test_evidence_requires_both_stages_exit_zero_and_lab_binding(tmp_path):
    rows = {"scripts/fp005_owner_validation.py": b"old"}
    root, prior_path, prior_sha, current_path, _ = _candidate(
        tmp_path, rows, {"scripts/fp005_owner_validation.py": b"new"},
    )
    security = tmp_path / "security.json"
    stage_a = tmp_path / "stage-a.json"
    _write(security, _security_evidence(prior_sha))
    with pytest.raises(ResumeContractError, match="PRIOR_STAGE_EVIDENCE_INCOMPLETE"):
        proposed_resume_plan(
            prior_manifest_path=prior_path, prior_sha256=prior_sha,
            current_manifest_path=current_path, prior_evidence_paths=[security], root=root,
        )
    bad = _stage_a_evidence(prior_sha)
    bad["labAfter"]["ledger"] = ["fp005_006"]
    _write(stage_a, bad)
    with pytest.raises(ResumeContractError, match="STAGE_A_AFTER_LEDGER_MISMATCH"):
        proposed_resume_plan(
            prior_manifest_path=prior_path, prior_sha256=prior_sha,
            current_manifest_path=current_path,
            prior_evidence_paths=[security, stage_a], root=root,
        )
    bad = _stage_a_evidence(prior_sha)
    bad["candidateSha256"] = "f" * 64
    _write(stage_a, bad)
    with pytest.raises(ResumeContractError, match="PRIOR_EVIDENCE_CANDIDATE_MISMATCH"):
        proposed_resume_plan(
            prior_manifest_path=prior_path, prior_sha256=prior_sha,
            current_manifest_path=current_path,
            prior_evidence_paths=[security, stage_a], root=root,
        )


def test_invalid_manifest_hash_and_candidate_binding_fail_closed(tmp_path):
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    prior_path = tmp_path / "prior.json"
    prior_path.write_text("{}\n", encoding="utf-8")
    with pytest.raises(ResumeContractError, match="MANIFEST_SHA256_MISMATCH"):
        proposed_resume_plan(
            prior_manifest_path=prior_path, prior_sha256="0" * 64,
            current_manifest_path=prior_path, root=root,
        )
    with pytest.raises(ResumeContractError, match="PRIOR_CANDIDATE_HASH_INVALID"):
        proposed_resume_plan(
            prior_manifest_path=prior_path, prior_sha256="short",
            current_manifest_path=prior_path, root=root,
        )


@pytest.mark.parametrize("revision", ["fp005_007", "fp005_008"])
def test_candidate_bound_evidence_before_after_and_failed_stage(tmp_path, revision):
    prior = "a" * 64
    contract = {"validationEvidenceContract": {
        "retainedLedger": revision, "focusedSourcePassedCount": 137,
    }}
    security = _security_evidence(prior)
    stage_a = _stage_a_evidence(prior)
    for evidence in (security, stage_a):
        evidence["labBefore"]["ledger"] = [revision]
        evidence["labAfter"]["ledger"] = [revision]
        for child in evidence["newResults"]:
            for key in ("labBefore", "labAfter"):
                if key in child:
                    child[key]["ledger"] = [revision]
    stage_a["explicitExpectedLedger"] = revision
    paths = [tmp_path / "security.json", tmp_path / "stage-a.json"]
    _write(paths[0], security)
    _write(paths[1], stage_a)
    assert len(verify_prior_evidence(paths, prior, prior_manifest=contract)) == 2
    for field, expected in (
        ("labBefore", "STAGE_A_BEFORE_LEDGER_MISMATCH"),
        ("labAfter", "STAGE_A_AFTER_LEDGER_MISMATCH"),
    ):
        bad = deepcopy(stage_a)
        bad[field]["ledger"] = ["fp005_006"]
        _write(paths[1], bad)
        with pytest.raises(ResumeContractError, match=expected):
            verify_prior_evidence(paths, prior, prior_manifest=contract)
    bad = deepcopy(stage_a)
    bad["status"] = "OWNER_EXECUTION_FAILED_STOP"
    bad["exitCode"] = 1
    _write(paths[1], bad)
    with pytest.raises(ResumeContractError, match="PRIOR_EVIDENCE_EXIT_NONZERO"):
        verify_prior_evidence(paths, prior, prior_manifest=contract)
    _write(paths[1], stage_a)
    wrong_contract = deepcopy(contract)
    wrong_contract["validationEvidenceContract"]["retainedLedger"] = "fp005_006"
    with pytest.raises(ResumeContractError, match="CANDIDATE_EVIDENCE_CONTRACT_INVALID"):
        verify_prior_evidence(paths, prior, prior_manifest=wrong_contract)
    with pytest.raises(ResumeContractError, match="PRIOR_EVIDENCE_CANDIDATE_MISMATCH"):
        verify_prior_evidence(paths, "b" * 64, prior_manifest=contract)


def test_cross_revision_plan_requires_full_validation(tmp_path):
    root, prior_path, prior_sha, current_path, _ = _candidate(
        tmp_path, {"scripts/fp005_owner_validation.py": b"old"},
        {"scripts/fp005_owner_validation.py": b"new"},
    )
    current = json.loads(current_path.read_text("utf-8"))
    current["validationEvidenceContract"]["retainedLedger"] = "fp005_008"
    digest = _write(current_path, current)
    current_path.with_suffix(".sha256").write_text(digest, encoding="ascii")
    plan = proposed_resume_plan(
        prior_manifest_path=prior_path, prior_sha256=prior_sha,
        current_manifest_path=current_path, root=root,
    )
    assert plan["status"] == "FULL_SECURITY_A_C_REQUIRED"
    assert plan["reusedEvidence"] == []


def test_negative_fixture_does_not_mutate_before_or_global_lab():
    bad = _stage_a_evidence("a" * 64)
    bad["labAfter"]["ledger"] = ["fp005_006"]
    assert bad["labBefore"]["ledger"] == ["fp005_007"]
    assert LAB["ledger"] == ["fp005_007"]
    assert _stage_a_evidence("a" * 64)["labAfter"]["ledger"] == ["fp005_007"]


def test_real_manifest_self_binding_rows_do_not_bypass_other_missing_hashes():
    from fp005_validation_resume import _hash_map

    manifest = {"proposedPublication": [
        {"path": "docs/fp005-publication-candidate.json"},
        {"path": "docs/fp005-publication-candidate.sha256"},
        {"path": "source.py", "sha256": "a" * 64},
    ]}
    assert _hash_map(manifest) == {"source.py": "a" * 64}
    manifest["proposedPublication"].append({"path": "unbound.py"})
    with pytest.raises(ResumeContractError, match="MANIFEST_BINDINGS_INVALID"):
        _hash_map(manifest)
