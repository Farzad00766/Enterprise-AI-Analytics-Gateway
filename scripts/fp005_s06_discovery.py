"""Bounded S06 discovery reproducer and generated preservation evidence; no SQL execution."""

import hashlib
import importlib.metadata
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START = "7d48631791c65d985d854a5e744ef6197338f39924c5c66229f4311d778963bf"
SNAPSHOT = "docs/fp005-s06-starting-candidate.json"
EVIDENCE = "docs/fp005-s06-discovery-results.json"
FOUNDATION = "docs/fp005-s06-foundation-results.json"
PROTECTED = "packages/persistence/src/eaag_persistence/fp004_identity.py"
CHANGED = "docs/13-development/open-issues-and-validation.md"
NEW = {
    SNAPSHOT, EVIDENCE, FOUNDATION, "scripts/fp005_s06_discovery.py",
    "docs/13-development/fp-005-s05-owner-engineering-acceptance.md",
    "docs/13-development/fp-005-s06-discovery.md",
}


def digest(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def dump(path, value):
    (ROOT / path).write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
    )


def main():
    candidate = "docs/fp005-publication-candidate.json"
    source = SNAPSHOT if (ROOT / SNAPSHOT).exists() else candidate
    raw = (ROOT / source).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == START
    baseline = json.loads(raw)
    if not (ROOT / SNAPSHOT).exists():
        (ROOT / SNAPSHOT).write_bytes(raw)
    for e in baseline["protectedPreservationBindings"]:
        assert digest(e["path"]) == (e.get("workingSha256") or e.get("sha256"))
    for e in baseline["exclusions"]:
        assert digest(e["path"]) == e["sha256"]
    for e in baseline["proposedPublication"]:
        if e.get("sha256") and e["path"] != CHANGED:
            assert digest(e["path"]) == e["sha256"]
    # Explicit offline source paths, never a production bootstrap.
    sys.path[:0] = [str(p) for p in sorted((ROOT / "packages").glob("*/src"))]
    from eaag_domain.audit import (
        ActorResolution,
        AuditEvent,
        AuditResource,
        EventType,
        Outcome,
        chain_record,
    )
    from eaag_domain.errors import DependencyUnavailable
    from eaag_domain.governance import Scope
    from eaag_domain.values import PrincipalReference, PrincipalType
    from eaag_persistence.fp004_identity import reconstruct_platform
    from eaag_persistence.fp005_audit import reconstruct_management_platform

    event = AuditEvent(
        "event-s06-discovery", EventType.ORGANIZATION_CHANGE,
        datetime(2026, 12, 17, tzinfo=UTC), Scope("platform"), "organization.create",
        Outcome.SUCCEEDED, "controlled-management", "request-s06", "correlation-s06",
        "internal", ActorResolution.AUTHENTICATED,
        principal=PrincipalReference("actor-s06", PrincipalType.HUMAN_USER),
        resource=AuditResource("org-s06", "organization"),
    )
    record = chain_record(event, 1, None)
    row = {
        "audit_event_id": event.audit_event_id, "schema_version": event.schema_version,
        "event_type": event.event_type.value, "occurred_at": event.occurred_at,
        "scope_type": "platform", "organization_id": None, "workspace_id": None,
        "principal_id": event.principal.principal_id,
        "principal_type": event.principal.principal_type.value, "action": event.action,
        "outcome": event.outcome.value, "reason_code": event.reason_code,
        "request_id": event.request_id, "correlation_id": event.correlation_id,
        "classification": event.classification, "actor_resolution": event.actor_resolution.value,
        "resource_id": event.resource.resource_id, "resource_kind": event.resource.kind,
        "resource_revision": None, "changed_field_names": [], "sequence": 1,
        "previous_digest": None, "integrity_digest": record.integrity_digest,
    }
    for key in (
        "execution_id", "policy_decision_id", "attempt_id", "destination_id",
        "initiating_principal_id", "initiating_principal_type",
        "executing_principal_id", "executing_principal_type",
    ):
        row[key] = None
    assert reconstruct_management_platform([row]) == [record]
    try:
        reconstruct_platform([row])
    except DependencyUnavailable as error:
        rejected = str(error)
    else:
        raise AssertionError("Reported interoperability defect not reproduced")
    runs = []
    for label, args in (
        ("ruff-discovery", ["-m", "ruff", "check", "scripts/fp005_s06_discovery.py"]),
        ("architecture", ["scripts/check_import_boundaries.py"]),
        ("pip-check", ["-m", "pip", "check"]),
        ("foundation", [
            "scripts/validate_foundation.py", "--require-jsonschema", "--require-openapi",
            "--output", FOUNDATION,
        ]),
    ):
        command = [sys.executable, "-B", *args]
        result = subprocess.run(
            command, cwd=ROOT, capture_output=True, text=True, check=False, timeout=120,
        )
        runs.append({"label": label, "command": command, "exitCode": result.returncode,
                     "stdout": result.stdout, "stderr": result.stderr})
    history = []
    if (ROOT / EVIDENCE).exists():
        prior = json.loads((ROOT / EVIDENCE).read_bytes())
        history = prior.get("previousExecutions", []) + [prior["runs"]]
    dump(EVIDENCE, {
        "status": "FP005-S06_BLOCKED_PROTECTED_IDENTITY_AUDIT_INTEGRATION",
        "startingInventorySha256": START, "startingSnapshot": SNAPSHOT,
        "ownerDecisions": ["S05-OWNER-ACCEPT-001", "S05-H01-OWNER-ACCEPT-001",
                           "S06-OWNER-AUTH-001"],
        "python": sys.version, "cwd": str(ROOT),
        "versions": {p: importlib.metadata.version(p) for p in ("pytest", "ruff", "SQLAlchemy")},
        "reproduction": {
            "command": ".venv-fp005/Scripts/python.exe -B scripts/fp005_s06_discovery.py",
            "S05Reader": "Accepted canonical resource-bearing event and verified digest",
            "IdentityReader": rejected, "protectedPath": PROTECTED,
            "protectedSha256": digest(PROTECTED), "protectedSourceChanged": False,
            "liveSQLExecuted": False,
            "conclusion": "Confirmed source incompatibility, not live failure",
        },
        "runs": runs, "previousExecutions": history,
        "s06TestSuitesExecuted": False,
        "historicalAcceptedBaseline": {"PASS": 803, "FAIL": 0, "SKIP": 19, "collected": 822},
        "formalAcceptance": {"PASS": 4, "BLOCKED": 51, "FAIL": 0, "NA": 0},
        "release": {"overall": "EAAG-FP-005_IN_PROGRESS", "GateA": "BLOCKED",
                    "Production": "DISABLED", "S07": "NOT_STARTED",
                    "S08": "NOT_STARTED", "FP006": "NOT_STARTED"},
        "runtimeActivated": False, "dependencyAcquisition": False,
        "requiredDecision": "Bounded protected reader/shared-reader hook change authorization",
        "report": "docs/13-development/fp-005-s06-discovery.md",
    })
    result = json.loads(raw)
    for e in result["proposedPublication"]:
        if e.get("sha256"):
            e["sha256"] = digest(e["path"])
    status = subprocess.check_output(
        ["git", "status", "--porcelain=v1", "-uall"], cwd=ROOT,
    ).decode()
    statuses = {line[3:]: line[:2] for line in status.splitlines()}
    original = {line[3:] for line in baseline["completeGitStatusPorcelainV1"].splitlines()}
    assert set(statuses) == original | NEW
    for path in sorted(NEW):
        result["proposedPublication"].append({
            "path": path, "status": statuses[path],
            "scope": "Owner authorized S06 acceptance/discovery evidence", "sha256": digest(path),
        })
    for e in result["authorizedChangeReconciliation"]:
        if e["path"] == CHANGED:
            e["currentWorkingSha256"] = digest(CHANGED)
    result["completeGitStatusPorcelainV1"] = status
    result["s06DiscoveryIncrement"] = {
        "status": "BLOCKED_PROTECTED_IDENTITY_AUDIT_INTEGRATION",
        "priorInventorySha256": START, "snapshot": SNAPSHOT, "newPaths": sorted(NEW),
        "changedExistingPaths": [CHANGED], "reclassifiedProtectedPaths": [],
        "evidence": EVIDENCE,
    }
    for key in ("proposed", "new", "directBindings"):
        result["counts"][key] += len(NEW)
    assert not subprocess.check_output(["git", "diff", "--cached", "--name-only"], cwd=ROOT)
    dump(candidate, result)
    (ROOT / "docs/fp005-publication-candidate.sha256").write_text(
        digest(candidate) + "  fp005-publication-candidate.json\n", encoding="ascii",
    )
    print(json.dumps({"blocker": rejected, "runs": runs, "counts": result["counts"],
                      "inventorySha256": digest(candidate)}, indent=2))


if __name__ == "__main__":
    main()
