"""Owner-controlled evidence-bound resume planner/executor for FP005-S06-H03.

PLAN verifies prior evidence hashes, candidate binding, lab/ledger identity,
audit/outbox preservation, protected/exclusion contracts and exact candidate
delta, then writes a hash-bound plan. RESUME requires the exact plan SHA256
approval, executes only planned affected/new gates, preserves prior evidence
separately and never issues engineering acceptance.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from uuid import uuid4

import fp005_bootstrap

ROOT = fp005_bootstrap.ROOT
EXPECTED_CLUSTER = "7720300443366457382"
EXPECTED_LEDGER = ["fp005_007"]
SELF_BINDINGS = {
    "docs/fp005-publication-candidate.json",
    "docs/fp005-publication-candidate.sha256",
}
ALLOWED_TOOLING_SCRIPTS = frozenset({
    "scripts/fp005_development_lab.py",
    "scripts/fp005_owner_validation.py",
    "scripts/fp005_validation_resume.py",
    "scripts/fp005_final_lab.py",
    "scripts/fp005_final_capacity.py",
    "scripts/fp005_h03_evidence.py",
    "scripts/fp005_final_profile.py",
    "scripts/fp005_final_profile_plugin.py",
    "scripts/fp004_final_lab.py",
    "scripts/fp005_h03_owner_validation.ps1",
    "scripts/fp005_h04_owner_validation.ps1",
    "scripts/fp005_migration_adapter.py",
    "scripts/fp004_migration_adapter.py",
    "scripts/fp004_final_profile.py",
    "scripts/fp005_capacity_validation.py",
    "scripts/fp005_capacity_support.py",
    "scripts/fp005_bootstrap.py",
    "scripts/fp005_h04_bootstrap_preflight.py",
    "scripts/fp005_h04_evidence.py",
    "scripts/fp005_retained_migration.py",
    "infrastructure/database/development/fp005-final-lab.json",
    "infrastructure/database/development/fp005-capacity-lab.json",
    "infrastructure/database/development/fp004-final-lab.json",
})
ALLOWED_TOOLING_TESTS = frozenset({
    "tests/fp005/test_owner_validation_foundation.py",
    "tests/fp005/test_owner_validation_resume.py",
    "tests/fp005/test_fp005_final_lab_harness.py",
    "tests/fp005/test_fp005_capacity_contract.py",
    "tests/fp005/test_fp004_final_target_contract.py",
    "tests/fp005/test_fp005_h03_evidence.py",
    "tests/fp005/test_fp005_h04_capacity_architecture.py",
    "tests/fp005/test_fp005_h04_evidence.py",
    "tests/fp005/test_fp005_h04_bootstrap.py",
    "tests/final_lab/test_fp005_capacity.py",
    "tests/final_lab/test_fp005_historical_capacity.py",
    "tests/final_lab/test_fp005_post_capacity.py",
})
REQUIRED_REMAINING_GATES = (
    "foundation", "pip-check", "migration-graph", "source-integrity",
)
GATE_DEPENDENCIES = {
    "validation_tooling": (
        "focused-source", "ruff-all-candidate-python", "architecture", "source-integrity",
    ),
    "tooling_tests": ("focused-source", "offline-regression", "ruff-all-candidate-python"),
    "documentation_evidence": ("foundation", "source-integrity"),
    "candidate_manifest_metadata": ("source-integrity",),
}
RED = {"product_runtime_source", "domain_application_contracts",
       "persistence_security_implementation", "database_migrations",
       "security_capability_tests", "validator_configuration", "dependency_manifests",
       "historical_evidence_modified", "validation_tooling_unclassified"}


class ResumeContractError(RuntimeError):
    pass


def candidate_evidence_contract(manifest, candidate_sha256):
    """Authority comes from the hash-verified candidate, never a caller's ledger option."""
    contract = manifest.get("validationEvidenceContract")
    if contract is None:
        # Historical H03 protocol. The actual R02 Owner candidate advanced to 008,
        # but its failed Stage A is still rejected independently by status/exit.
        if candidate_sha256 == (
            "63a273d8450f9b0528c67f69669f395bd2cd9a06e89897ac360982a74d1dd3c4"
        ):
            return ["fp005_008"], None
        if candidate_sha256 == (
            "5a10fc9f02955eca2dbb07ff691b7754e04172b33c381c455a59692c2a85e41f"
        ):
            return ["fp005_007"], 137
        raise ResumeContractError("CANDIDATE_EVIDENCE_CONTRACT_REQUIRED")
    if not isinstance(contract, dict):
        raise ResumeContractError("CANDIDATE_EVIDENCE_CONTRACT_INVALID")
    revision = contract.get("retainedLedger")
    count = contract.get("focusedSourcePassedCount")
    if revision not in {"fp005_007", "fp005_008"} or (
        count is not None and (type(count) is not int or count < 1)
    ):
        raise ResumeContractError("CANDIDATE_EVIDENCE_CONTRACT_INVALID")
    return [revision], count


def _default_output():
    return Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode/fp005-resume-evidence"


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _canonical_sha(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _archive_write(output_dir, filename, payload):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / filename
    if path.exists():
        path.rename(directory / f"{path.stem}-{uuid4().hex}.json")
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return path


def load_manifest(path, expected_sha256):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ResumeContractError("MANIFEST_SHA256_MISMATCH")
    value = json.loads(raw.decode("utf-8"))
    if not isinstance(value, dict):
        raise ResumeContractError("MANIFEST_INVALID")
    return value


def _hash_map(manifest):
    rows = manifest.get("proposedPublication")
    if not isinstance(rows, list):
        raise ResumeContractError("MANIFEST_BINDINGS_INVALID")
    result = {}
    seen = set()
    for row in rows:
        path, digest = row.get("path"), row.get("sha256")
        if not isinstance(path, str):
            raise ResumeContractError("MANIFEST_BINDINGS_INVALID")
        if path in seen:
            raise ResumeContractError("MANIFEST_DUPLICATE_PATH")
        seen.add(path)
        if path in SELF_BINDINGS and digest is None:
            # Publication inventories include these two metadata rows deliberately
            # without a recursive self-hash; verify_current_candidate validates
            # their exact exception set and detached hash separately.
            continue
        if not isinstance(path, str) or not isinstance(digest, str):
            raise ResumeContractError("MANIFEST_BINDINGS_INVALID")
        if path in result:
            raise ResumeContractError("MANIFEST_DUPLICATE_PATH")
        result[path] = digest
    return result


def _binding_group(manifest, key):
    rows = manifest.get(key)
    if not isinstance(rows, list):
        raise ResumeContractError("MANIFEST_PRESERVATION_INVALID")
    result = {}
    for row in rows:
        path = row.get("path")
        digest = row.get("workingSha256") or row.get("sha256")
        if not isinstance(path, str) or not isinstance(digest, str):
            raise ResumeContractError("MANIFEST_PRESERVATION_INVALID")
        result[path] = digest
    return result


def verify_current_candidate(root, manifest):
    root = Path(root).resolve()
    rows = _hash_map(manifest)
    for path, digest in rows.items():
        candidate = Path(path)
        if (
            candidate.is_absolute() or ".." in candidate.parts
            or re.fullmatch(r"[0-9a-f]{64}", digest) is None
        ):
            raise ResumeContractError("CANDIDATE_BINDING_INVALID")
        file_path = (root / candidate).resolve()
        if not file_path.is_relative_to(root) or not file_path.is_file():
            raise ResumeContractError("CANDIDATE_FILE_MISSING")
        if hashlib.sha256(file_path.read_bytes()).hexdigest() != digest:
            raise ResumeContractError("CANDIDATE_SOURCE_MISMATCH")
    for key in ("protectedPreservationBindings", "exclusions"):
        for path, digest in _binding_group(manifest, key).items():
            file_path = (root / path).resolve()
            if not file_path.is_relative_to(root) or not file_path.is_file():
                raise ResumeContractError("PRESERVATION_FILE_MISSING")
            if hashlib.sha256(file_path.read_bytes()).hexdigest() != digest:
                raise ResumeContractError("PROTECTED_OR_EXCLUSION_MISMATCH")
    exceptions = manifest.get("selfBindingExceptions")
    if not isinstance(exceptions, list) or set(exceptions) != SELF_BINDINGS or (
        len(exceptions) != len(SELF_BINDINGS)
    ):
        raise ResumeContractError("SELF_BINDING_EXCEPTIONS_INVALID")
    if set(exceptions) & set(rows):
        raise ResumeContractError("SELF_BINDING_EXCEPTIONS_INVALID")


def _classify_path(path, *, added):
    if path in ALLOWED_TOOLING_SCRIPTS:
        return "validation_tooling"
    if path in ALLOWED_TOOLING_TESTS:
        return "tooling_tests"
    if path.startswith("infrastructure/database/migrations/"):
        return "database_migrations"
    if path.startswith("packages/persistence/src/"):
        return "persistence_security_implementation"
    if path.startswith(("packages/domain/src/", "packages/application/src/",
                        "packages/identity-adapters/src/", "packages/policy-engine/src/")):
        return "domain_application_contracts"
    if path.startswith("apps/"):
        return "product_runtime_source"
    if path in {"pyproject.toml", "package.json", "package-lock.json",
                "pnpm-lock.yaml", "yarn.lock"} or path.startswith("requirements"):
        return "dependency_manifests"
    if path in {"scripts/validate_foundation.py", "scripts/validate_hardening.py",
                "scripts/check_import_boundaries.py", "docs/foundation-manifest.json"}:
        return "validator_configuration"
    if path.startswith("tests/"):
        return "security_capability_tests"
    if path.startswith("scripts/"):
        return "validation_tooling_unclassified"
    if path.startswith("docs/"):
        if not added and re.fullmatch(r"docs/fp005-s06-.*owner-evidence\.json", path):
            return "historical_evidence_modified"
        return "documentation_evidence"
    return "unknown_dependency"


def compute_delta(prior_manifest, current_manifest):
    prior = _hash_map(prior_manifest)
    current = _hash_map(current_manifest)
    for key in ("protectedPreservationBindings", "exclusions"):
        if _binding_group(prior_manifest, key) != _binding_group(current_manifest, key):
            raise ResumeContractError("PROTECTED_OR_EXCLUDED_BINDINGS_CHANGED")
    if set(prior_manifest.get("selfBindingExceptions", [])) != set(
        current_manifest.get("selfBindingExceptions", [])
    ):
        raise ResumeContractError("SELF_BINDING_CONTRACT_CHANGED")
    changed = sorted(p for p in prior.keys() & current.keys() if prior[p] != current[p])
    removed = sorted(prior.keys() - current.keys())
    added = sorted(current.keys() - prior.keys())
    rows = [
        {"path": p, "change": "modified", "priorSha256": prior[p],
         "currentSha256": current[p], "category": _classify_path(p, added=False)}
        for p in changed
    ] + [
        {"path": p, "change": "added", "priorSha256": None,
         "currentSha256": current[p], "category": _classify_path(p, added=True)}
        for p in added
    ] + [
        {"path": p, "change": "removed", "priorSha256": prior[p],
         "currentSha256": None, "category": "removed_path"} for p in removed
    ]
    categories = sorted({row["category"] for row in rows})
    return {
        "changed": [row for row in rows if row["change"] == "modified"],
        "added": [row for row in rows if row["change"] == "added"],
        "removed": [row for row in rows if row["change"] == "removed"],
        "categories": categories,
        "allowsToolingResume": (
            not removed and not any(category in RED or category == "unknown_dependency"
                                    for category in categories)
        ),
        "gateDependencies": GATE_DEPENDENCIES,
    }


def _verify_audit_snapshot(value, label):
    required = ("eventsCount", "maxSequence", "eventsSha256",
                "outboxCount", "outboxSha256")
    if not isinstance(value, dict) or any(k not in value for k in required):
        raise ResumeContractError(f"{label}_AUDIT_SNAPSHOT_INVALID")
    if (
        type(value["eventsCount"]) is not int or value["eventsCount"] <= 0
        or type(value["maxSequence"]) is not int or value["maxSequence"] <= 0
        or type(value["outboxCount"]) is not int or value["outboxCount"] <= 0
        or re.fullmatch(r"[0-9a-f]{64}", str(value["eventsSha256"])) is None
        or re.fullmatch(r"[0-9a-f]{64}", str(value["outboxSha256"])) is None
    ):
        raise ResumeContractError(f"{label}_AUDIT_SNAPSHOT_INVALID")


def _verify_lab(value, label, expected_ledger=EXPECTED_LEDGER):
    if not isinstance(value, dict) or value.get("clusterId") != EXPECTED_CLUSTER:
        raise ResumeContractError(f"{label}_CLUSTER_MISMATCH")
    if value.get("ledger") != expected_ledger:
        raise ResumeContractError(f"{label}_LEDGER_MISMATCH")


def _passed(stdout, expected):
    if not isinstance(stdout, str) or not re.search(
        rf"\b{expected} passed\b", stdout,
    ):
        return False
    return not re.search(r"\b\d+ (?:failed|error|errors)\b", stdout)


def _verify_stage_security(value, prior, expected_ledger=EXPECTED_LEDGER):
    if value.get("status") != "OWNER_SECURITY_AND_RETAINED_LAB_REPEATABILITY_PASSED":
        raise ResumeContractError("SECURITY_STATUS_INVALID")
    if value.get("productionAllowed") is not False:
        raise ResumeContractError("SECURITY_PRODUCTION_FLAG_INVALID")
    if value.get("fixtureManifestBefore") is not False or value.get(
        "fixtureManifestAfter"
    ) is not False:
        raise ResumeContractError("SECURITY_FIXTURE_MANIFEST_NOT_ABSENT")
    _verify_lab(value.get("labBefore"), "SECURITY_BEFORE", expected_ledger)
    _verify_lab(value.get("labAfter"), "SECURITY_AFTER", expected_ledger)
    _verify_audit_snapshot(value.get("auditBaseline"), "SECURITY_BASELINE")
    _verify_audit_snapshot(value.get("auditAfter"), "SECURITY_AFTER")
    children = value.get("newResults")
    if not isinstance(children, list):
        raise ResumeContractError("SECURITY_GATES_MISSING")
    expected = {
        "focused-security-suite": 20,
        "engineering-lab-repeat-1": 42,
        "engineering-lab-repeat-2": 42,
    }
    found = {}
    for child in children:
        label = child.get("label") if isinstance(child, dict) else None
        if label in expected:
            if label in found:
                raise ResumeContractError("SECURITY_DUPLICATE_GATE")
            found[label] = child
    if set(found) != set(expected):
        raise ResumeContractError("SECURITY_REQUIRED_GATE_MISSING")
    for label, count in expected.items():
        child = found[label]
        if (
            child.get("exitCode") != 0
            or child.get("candidateSha256") != prior
            or not _passed(child.get("stdout"), count)
            or child.get("fixtureManifestBefore") is not False
            or child.get("fixtureManifestAfter") is not False
            or child.get("auditBaselinePreserved") is not True
            or child.get("auditPreservationErrorType") is not None
        ):
            raise ResumeContractError("SECURITY_GATE_EVIDENCE_INVALID")
        _verify_lab(child.get("labBefore"), "SECURITY_CHILD_BEFORE", expected_ledger)
        _verify_lab(child.get("labAfter"), "SECURITY_CHILD_AFTER", expected_ledger)
        _verify_audit_snapshot(child.get("auditAfter"), "SECURITY_CHILD_AUDIT")
    return {
        "requiredGates": sorted(expected), "reusableGates": sorted(expected),
    }


def _verify_stage_a(value, prior, expected_ledger=EXPECTED_LEDGER, source_count=137):
    if value.get("status") != "OWNER_STAGE_A_PASSED":
        raise ResumeContractError("STAGE_A_STATUS_INVALID")
    if source_count is None:
        raise ResumeContractError("CANDIDATE_SOURCE_COUNT_UNVERIFIED")
    if value.get("productionAllowed") is not False:
        raise ResumeContractError("STAGE_A_PRODUCTION_FLAG_INVALID")
    if value.get("explicitExpectedLedger") != expected_ledger[0]:
        raise ResumeContractError("STAGE_A_EXPLICIT_LEDGER_INVALID")
    if value.get("fixtureManifestBefore") is not False or value.get(
        "fixtureManifestAfter"
    ) is not False:
        raise ResumeContractError("STAGE_A_FIXTURE_MANIFEST_NOT_ABSENT")
    _verify_lab(value.get("labBefore"), "STAGE_A_BEFORE", expected_ledger)
    _verify_lab(value.get("labAfter"), "STAGE_A_AFTER", expected_ledger)
    _verify_audit_snapshot(value.get("auditBaseline"), "STAGE_A_BASELINE")
    _verify_audit_snapshot(value.get("auditAfter"), "STAGE_A_AFTER")
    children = value.get("newResults")
    if not isinstance(children, list):
        raise ResumeContractError("STAGE_A_GATES_MISSING")
    expected = {
        "focused-source-migration-and-contract": source_count,
        "focused-postgresql-capability": 22,
        "actual-lab-repair-and-negative-controls": 42,
    }
    found = {}
    for child in children:
        label = child.get("label") if isinstance(child, dict) else None
        if label in expected:
            if label in found:
                raise ResumeContractError("STAGE_A_DUPLICATE_GATE")
            found[label] = child
    if set(found) != set(expected):
        raise ResumeContractError("STAGE_A_REQUIRED_GATE_MISSING")
    for label, count in expected.items():
        child = found[label]
        if child.get("exitCode") != 0 or not _passed(child.get("stdout"), count):
            raise ResumeContractError("STAGE_A_GATE_EVIDENCE_INVALID")
    return {
        "requiredGates": sorted(expected),
        "reusableGates": ["focused-postgresql-capability",
                          "actual-lab-repair-and-negative-controls"],
    }


def verify_prior_evidence(paths, prior_sha256, *, prior_manifest=None):
    if (
        not isinstance(prior_sha256, str)
        or re.fullmatch(r"[0-9a-f]{64}", prior_sha256) is None
    ):
        raise ResumeContractError("PRIOR_CANDIDATE_HASH_INVALID")
    if not paths:
        raise ResumeContractError("PRIOR_STAGE_EVIDENCE_REQUIRED")
    expected_ledger, source_count = candidate_evidence_contract(
        prior_manifest or {}, prior_sha256,
    )
    stages = {}
    result = []
    for raw_path in paths:
        path = Path(raw_path)
        raw = path.read_bytes()
        value = json.loads(raw.decode("utf-8"))
        if not isinstance(value, dict) or value.get("candidateSha256") != prior_sha256:
            raise ResumeContractError("PRIOR_EVIDENCE_CANDIDATE_MISMATCH")
        stage = value.get("stage")
        if stage not in {"SECURITY", "A"} or stage in stages:
            raise ResumeContractError("PRIOR_EVIDENCE_STAGE_INVALID")
        if value.get("formalS07S08Acceptance") is not False:
            raise ResumeContractError("PRIOR_EVIDENCE_ACCEPTANCE_FLAG_INVALID")
        top_exit = value.get("exitCode")
        if top_exit is not None and top_exit != 0:
            raise ResumeContractError("PRIOR_EVIDENCE_EXIT_NONZERO")
        if stage == "SECURITY":
            detail = _verify_stage_security(value, prior_sha256, expected_ledger)
        else:
            detail = _verify_stage_a(value, prior_sha256, expected_ledger, source_count)
        stages[stage] = detail
        result.append({
            "path": str(path), "sha256": hashlib.sha256(raw).hexdigest(),
            "stage": stage, "status": value["status"],
            "candidateSha256": prior_sha256,
            "exitCode": 0 if top_exit is not None else "derived_from_children",
            "lab": value.get("labAfter"), **detail,
        })
    if set(stages) != {"SECURITY", "A"}:
        raise ResumeContractError("PRIOR_STAGE_EVIDENCE_INCOMPLETE")
    return result


def proposed_resume_plan(
    *, prior_manifest_path, prior_sha256, current_manifest_path,
    prior_evidence_paths=(), root=ROOT,
):
    if re.fullmatch(r"[0-9a-f]{64}", str(prior_sha256)) is None:
        raise ResumeContractError("PRIOR_CANDIDATE_HASH_INVALID")
    prior_manifest = load_manifest(prior_manifest_path, prior_sha256)
    current_raw = Path(current_manifest_path).read_bytes()
    current_sha = hashlib.sha256(current_raw).hexdigest()
    detached = Path(current_manifest_path).with_suffix(".sha256")
    if detached.exists() and detached.read_text(encoding="ascii").split()[0] != current_sha:
        raise ResumeContractError("CURRENT_DETACHED_SHA256_MISMATCH")
    current_manifest = load_manifest(current_manifest_path, current_sha)
    verify_current_candidate(root, current_manifest)
    delta = compute_delta(prior_manifest, current_manifest)
    prior_ledger, _ = candidate_evidence_contract(prior_manifest, prior_sha256)
    current_ledger, _ = candidate_evidence_contract(current_manifest, current_sha)
    if (
        not delta["allowsToolingResume"] or prior_ledger != current_ledger
        or current_manifest.get("requiresFullSecurityAC") is True
    ):
        return {
            "status": "FULL_SECURITY_A_C_REQUIRED",
            "reason": "PRODUCT_PROTECTED_SECURITY_RUNTIME_OR_VALIDATOR_DELTA",
            "priorCandidateSha256": prior_sha256,
            "currentCandidateSha256": current_sha,
            "delta": delta,
            "candidateManifestMetadata": {
                "priorCandidateSha256": prior_sha256,
                "currentCandidateSha256": current_sha,
                "classification": "candidate_manifest_metadata",
            },
            "reusedEvidence": [], "newExecutions": [],
            "formalAcceptanceEligible": False, "requiresOwnerApproval": True,
            "fullFallbackCommands": [
                "fp005_owner_validation.py --stage SECURITY --expected-ledger fp005_008",
                "fp005_owner_validation.py --stage A --expected-ledger fp005_008",
                "fp005_owner_validation.py --stage C --expected-ledger fp005_008",
            ],
        }
    evidence = verify_prior_evidence(
        prior_evidence_paths, prior_sha256, prior_manifest=prior_manifest,
    )
    affected = set(["source-integrity"])
    for category in delta["categories"]:
        affected.update(GATE_DEPENDENCIES.get(category, ()))
    new_executions = sorted(affected | set(REQUIRED_REMAINING_GATES))
    body = {
        "status": "RESUME_PROPOSAL_READY_FOR_OWNER_APPROVAL",
        "priorCandidateSha256": prior_sha256,
        "currentCandidateSha256": current_sha,
        "delta": delta,
        "candidateManifestMetadata": {
            "priorCandidateSha256": prior_sha256,
            "currentCandidateSha256": current_sha,
            "classification": "candidate_manifest_metadata",
            "requiresSourceIntegrity": True,
        },
        "priorEvidence": evidence,
        "reusedEvidence": evidence,
        "reusedPriorStages": [
            "SECURITY", "STAGE_A_POSTGRESQL_CAPABILITY_AND_FULL_LAB",
        ],
        "affectedGates": sorted(affected),
        "newExecutions": new_executions,
        "gateDependencies": GATE_DEPENDENCIES,
        "formalAcceptanceEligible": False,
        "requiresOwnerApproval": True,
        "approvalInstruction": (
            "Owner must inspect the plan file and supply its exact planSha256 "
            "to --approve-plan-sha256 for RESUME execution."
        ),
        "limitations": [
            "Local SHA256 evidence provenance is not external attestation.",
            "Historical evidence is never relabeled as newly executed.",
            "Any mismatch or unknown dependency falls back to full SECURITY -> A -> C.",
            "No engineering acceptance is issued by resume execution.",
        ],
    }
    body["planSha256"] = _canonical_sha(body)
    return body


def verify_plan_approval(plan, recomputed, approved_sha256):
    if (
        not isinstance(plan, dict)
        or plan.get("status") != "RESUME_PROPOSAL_READY_FOR_OWNER_APPROVAL"
        or plan.get("planSha256") != recomputed.get("planSha256")
        or approved_sha256 != recomputed.get("planSha256")
        or plan.get("currentCandidateSha256") != recomputed.get("currentCandidateSha256")
    ):
        raise ResumeContractError("OWNER_PLAN_APPROVAL_MISMATCH")
    return True


def _current_lab_snapshot():
    from fp005_capability_fixture import MANIFEST_FILENAME
    from fp005_development_lab import STATE, engine, verify_db
    from sqlalchemy import text

    if (STATE.parent / MANIFEST_FILENAME).exists():
        raise ResumeContractError("FIXTURE_RECOVERY_PREFLIGHT_REQUIRED")
    e = engine()
    try:
        with e.connect() as c:
            verify_db(c)
            return {
                "clusterId": c.execute(text(
                    "SELECT system_identifier::text FROM pg_control_system()"
                )).scalar_one(),
                "ledger": c.execute(text(
                    "SELECT version_num FROM s02_migrations.alembic_version"
                )).scalars().all(),
                "fixtureManifestAbsent": True,
            }
    finally:
        e.dispose()


def _execution_env():
    fp005_bootstrap.bootstrap()
    return fp005_bootstrap.child_environment(extra={
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "EAAG_FP004_RUN_POSTGRESQL": "0",
        "EAAG_ENG_LAB_RUN": "owned-fp005-s06",
    })


def _run_gate(gate, *, env, output_dir):
    fp005_bootstrap.bootstrap()
    import fp005_owner_validation as owner

    if gate == "source-integrity":
        candidate = owner.source_integrity()
        return {"gate": gate, "execution": "new", "exitCode": 0,
                "candidateSha256": candidate,
                "stdout": json.dumps({"sourceIntegrity": "PASS"}), "stderr": ""}
    if gate == "foundation":
        child = owner.run_foundation_gate(
            root=ROOT, env=env,
            arguments=["scripts/validate_foundation.py",
                       "--require-jsonschema", "--require-openapi"],
            output_dir=output_dir,
        )
        child["gate"] = gate
        child["execution"] = "new"
        child["candidateSha256"] = owner.source_integrity()
        return child
    if gate == "focused-source":
        command = fp005_bootstrap.python_command(
            "-m", "pytest", "-p", "no:cacheprovider",
            *owner.FOCUSED_SOURCE_TESTS, "-q",
        )
    elif gate == "offline-regression":
        command = fp005_bootstrap.python_command(
            "-m", "pytest", "-p", "no:cacheprovider", "tests/fp005",
            "tests/parity/test_organization_workspace_contracts.py",
            "tests/context/test_context_resolution.py",
            "tests/context/test_context_migration.py",
            "tests/context/test_scope_aware_continuity.py", "tests/policy", "tests/fp004",
            "tests/audit", "tests/architecture", "-q",
        )
    elif gate == "ruff-all-candidate-python":
        manifest = json.loads((ROOT / "docs/fp005-publication-candidate.json").read_bytes())
        python = [row["path"] for row in manifest["proposedPublication"]
                  if row["path"].endswith(".py")]
        command = fp005_bootstrap.python_command("-m", "ruff", "check", *python)
    elif gate == "architecture":
        command = fp005_bootstrap.python_command("scripts/check_import_boundaries.py")
    elif gate == "pip-check":
        command = fp005_bootstrap.python_command("-m", "pip", "check")
    elif gate == "migration-graph":
        command = fp005_bootstrap.python_command(
            "-m", "pytest", "-p", "no:cacheprovider",
            "tests/audit/test_audit_lease_hardening.py::AuditLeaseOfflineContracts::"
            "test_incremental_graph_single_head_and_exact_predecessor", "-q",
        )
    else:
        raise ResumeContractError("UNKNOWN_GATE")
    result = subprocess.run(
        command, cwd=ROOT, env=env, capture_output=True, text=True,
        timeout=600, check=False,
    )
    return {
        "gate": gate, "execution": "new", "command": command, "cwd": str(ROOT),
        "exitCode": result.returncode, "stdout": result.stdout, "stderr": result.stderr,
    }


def execute_resume(
    *, prior_manifest_path, prior_sha256, current_manifest_path,
    prior_evidence_paths, plan_file, approve_plan_sha256, expected_ledger,
    output_dir=None,
):
    if expected_ledger not in {"fp005_007", "fp005_008"}:
        raise ResumeContractError("UNEXPECTED_LEDGER_EXPLICIT_REVIEW_REQUIRED")
    expected_ledger_list = [expected_ledger]
    output_dir = Path(output_dir) if output_dir is not None else _default_output()
    plan = json.loads(Path(plan_file).read_bytes())
    recomputed = proposed_resume_plan(
        prior_manifest_path=prior_manifest_path, prior_sha256=prior_sha256,
        current_manifest_path=current_manifest_path,
        prior_evidence_paths=prior_evidence_paths,
    )
    verify_plan_approval(plan, recomputed, approve_plan_sha256)
    verified_manifest = load_manifest(
        current_manifest_path, recomputed["currentCandidateSha256"],
    )
    bound_ledger, _ = candidate_evidence_contract(
        verified_manifest, recomputed["currentCandidateSha256"],
    )
    if expected_ledger_list != bound_ledger:
        raise ResumeContractError("CANDIDATE_LEDGER_OPTION_MISMATCH")
    fp005_bootstrap.bootstrap()
    import fp005_owner_validation as owner

    report = {
        "stage": "RESUME", "status": "RUNNING_OWNER_RESUME",
        "priorCandidateSha256": prior_sha256,
        "currentCandidateSha256": recomputed["currentCandidateSha256"],
        "planSha256": plan["planSha256"], "productionAllowed": False,
        "formalS07S08Acceptance": False, "formalAcceptanceIssued": False,
        "reusedEvidence": recomputed["reusedEvidence"],
        "reusedPriorStages": recomputed["reusedPriorStages"],
        "newExecutions": [], "delta": recomputed["delta"],
        "gateImpact": {
            "affectedGates": recomputed["affectedGates"],
            "newExecutions": recomputed["newExecutions"],
        },
    }
    code = 0
    try:
        before = _current_lab_snapshot()
        _verify_lab(before, "RESUME_LIVE_BEFORE", expected_ledger_list)
        report["labBefore"] = before
        if owner.source_integrity() != recomputed["currentCandidateSha256"]:
            raise ResumeContractError("CURRENT_CANDIDATE_INTEGRITY_MISMATCH")
        env = _execution_env()
        for gate in recomputed["newExecutions"]:
            record = _run_gate(gate, env=env, output_dir=output_dir)
            report["newExecutions"].append(record)
            if record.get("exitCode") != 0:
                raise ResumeContractError("OWNER_RESUME_GATE_FAILED")
        after = _current_lab_snapshot()
        _verify_lab(after, "RESUME_LIVE_AFTER", expected_ledger_list)
        report["labAfter"] = after
        if owner.source_integrity() != recomputed["currentCandidateSha256"]:
            raise ResumeContractError("CURRENT_CANDIDATE_INTEGRITY_MISMATCH")
        report["status"] = "OWNER_RESUME_TOOLING_EQUIVALENCE_PASSED_NOT_S06_ACCEPTANCE"
    except Exception as error:
        code = 2 if isinstance(error, ResumeContractError) and str(error).startswith(
            ("UNEXPECTED_LEDGER", "OWNER_PLAN", "FIXTURE_")
        ) else 1
        report["status"] = (
            "OWNER_RESUME_PREREQUISITE_BLOCKED" if code == 2
            else "OWNER_RESUME_FAILED_STOP"
        )
        report["errorType"] = type(error).__name__
        report["reason"] = str(error) if isinstance(error, ResumeContractError) else None
        code = code or 1
    path = _archive_write(output_dir, "stage-resume-results.json", report)
    print(json.dumps({"status": report["status"], "evidence": str(path), "exitCode": code}))
    return code


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["PLAN", "RESUME"], default="PLAN")
    parser.add_argument("--prior-manifest", required=True)
    parser.add_argument("--prior-sha256", required=True)
    parser.add_argument("--current-manifest", required=True)
    parser.add_argument("--prior-evidence", action="append", default=[])
    parser.add_argument("--plan-file")
    parser.add_argument("--approve-plan-sha256")
    parser.add_argument("--expected-ledger", choices=["fp005_003", "fp005_004",
                                                     "fp005_005", "fp005_006",
                                                     "fp005_007", "fp005_008"])
    parser.add_argument("--output-dir")
    args = parser.parse_args(argv)
    output_dir = Path(args.output_dir) if args.output_dir else _default_output()
    try:
        if args.stage == "PLAN":
            plan = proposed_resume_plan(
                prior_manifest_path=args.prior_manifest,
                prior_sha256=args.prior_sha256,
                current_manifest_path=args.current_manifest,
                prior_evidence_paths=args.prior_evidence,
            )
            path = _archive_write(output_dir, "resume-plan-results.json", plan)
            code = 0 if plan.get("status") == "RESUME_PROPOSAL_READY_FOR_OWNER_APPROVAL" else 2
            print(json.dumps({
                "status": plan["status"], "planSha256": plan.get("planSha256"),
                "evidence": str(path), "exitCode": code,
            }))
            return code
        if not args.plan_file or not args.approve_plan_sha256 or not args.expected_ledger:
            raise ResumeContractError("OWNER_PLAN_APPROVAL_REQUIRED")
        return execute_resume(
            prior_manifest_path=args.prior_manifest, prior_sha256=args.prior_sha256,
            current_manifest_path=args.current_manifest,
            prior_evidence_paths=args.prior_evidence,
            plan_file=args.plan_file, approve_plan_sha256=args.approve_plan_sha256,
            expected_ledger=args.expected_ledger, output_dir=output_dir,
        )
    except (OSError, ValueError, ResumeContractError) as error:
        reason = (
            str(error) if isinstance(error, ResumeContractError)
            else type(error).__name__
        )
        print(json.dumps({
            "status": "OWNER_RESUME_PREREQUISITE_BLOCKED",
            "reason": reason, "exitCode": 2, "formalAcceptanceEligible": False,
        }))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
