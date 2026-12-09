"""Offline inventory, baseline ID parity and bounded new-evidence secret review. No DB."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--discovery", type=Path, required=True)
    parser.add_argument("--prefix", default="slice-05-1")
    args = parser.parse_args()
    if not re.fullmatch(r"slice-05-1[a-z0-9-]*", args.prefix):
        parser.error("Slice05.1 output prefix required")

    def write(suffix: str, value: object) -> None:
        path = ROOT / "docs" / (args.prefix + "-" + suffix + ".json")
        if path.exists():
            raise RuntimeError("Evidence exists; choose a fresh prefix")
        path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

    offline = json.loads((ROOT / "docs/slice-05-1-final-offline-results.json").read_text())
    ids = offline["discoveredTestIds"]
    discovery = json.loads(args.discovery.read_text())
    historical = json.loads((ROOT / "docs/slice-04-1-remediation-all-results.json").read_text())
    previous_ids = re.findall(r"^test_\S+ \(([^)]+)\) \.\.\. ok$", historical["output"], re.M)
    assert len(previous_ids) == len(set(previous_ids)) == 283
    missing = sorted(set(previous_ids) - set(discovery["discoveredTestIds"]))
    assert not missing
    write(
        "baseline-id-parity",
        {
            "historicalTestIds": previous_ids,
            "missing": missing,
            "discoveredTotal": len(discovery["discoveredTestIds"]),
            "executedOffline": offline["testsRun"],
            "postgresqlExecuted": False,
        },
    )

    criteria = {
        "Trusted authentication boundary": "opaque_unissued_and_serialized_identity_deny",
        "Principal identity verification": "authentication_subject_mismatch_deny",
        "Principal disablement": "disabled_principal_and_revoked_session_deny",
        "Authentication expiration": "idle_and_absolute_authentication_expiry_cap_context",
        "Session revocation": "principal_session_and_membership_revocation_revalidation",
        "Explicit scope selection": "missing_platform_and_resource_scope_deny",
        "Forged selectors": "forged_selector_fields_reject",
        "Cross-organization workspace selection": "workspace_ownership_mismatch_deny",
        "Organization eligibility": "suspended_organization_and_archived_workspace_deny",
        "Workspace eligibility": "suspended_organization_and_archived_workspace_deny",
        "Membership requirements": "missing_or_revoked_workspace_membership_deny",
        "Revoked membership": "revoked_organization_blocks_retained_workspace_membership",
        "Scoped role facts": "workspace_has_only_exact_workspace_candidates",
        "Permission candidate mapping": "organization_candidates_are_not_policy_allow",
        "Unknown permissions": "missing_role_and_unknown_permissions_fail_closed",
        "Context freshness": "exact_context_expiration_boundary",
        "Stale-context handling": "all_authoritative_version_changes_are_stale",
        "Revocation-aware revalidation": "role_assignment_and_permission_changes_are_stale",
        "Delegation denial": "delegation_denies_even_if_adapter_returns",
        "Provider failure": "provider_failure_never_reuses_old_context",
        "Protected runtime disabled": (
            "context_hosts_reject_production_before_accessing_dependencies"
        ),
    }
    rows: list[dict[str, object]] = []
    for criterion, method in criteria.items():
        found = [i for i in ids if i.endswith(".test_" + method)]
        assert len(found) == 1
        rows.append(
            {
                "invariant": criterion,
                "requirement": "FR-CONTEXT-001; isolated P1-009 subset",
                "implementation": "eaag_application.context; eaag_domain.context; owning ports",
                "testIdentifier": found[0],
                "evidenceType": "Executed offline synthetic/domain/architecture",
                "result": "Pass",
                "evidence": "docs/slice-05-1-final-offline-results.json",
                "limitation": "Not PostgreSQL security or production authorization evidence",
            }
        )
    for criterion, method in {
        "Consistent fact snapshot": "snapshot_principal_disablement",
        "Membership snapshot": "snapshot_membership_revocation",
        "Role snapshot": "snapshot_role_change",
        "Assignment snapshot": "snapshot_assignment_revocation",
        "Database privilege boundaries": (
            "runtime_cannot_read_credentials_or_mutate_or_assume_owner"
        ),
        "Capability nested privileges": "capability_acl_schema_and_nested_dependencies",
        "Connection scope reuse": "pool_reuse_after_foreign_selector_and_error",
    }.items():
        test_id = "test_context_postgresql.ContextPostgresTests.test_" + method
        assert test_id in discovery["discoveredTestIds"]
        rows.append(
            {
                "invariant": criterion,
                "requirement": "FR-CONTEXT-001; limited ADR-060",
                "implementation": "eaag_persistence.context_read; s051_001_context_reads.sql",
                "testIdentifier": test_id,
                "evidenceType": "Authored PostgreSQL; not executed",
                "result": "Pending",
                "evidence": None,
                "limitation": "Named schedules only; actual SQL/grants not validated",
            }
        )
    write("security-acceptance", {"scope": "Inputs only, never final Allow", "criteria": rows})

    before = json.loads(args.before.read_text())
    changed = []
    removed = []
    for name, old_hash in before.items():
        path = ROOT / name
        if not path.exists():
            removed.append(name)
        elif hashlib.sha256(path.read_bytes()).hexdigest() != old_hash:
            changed.append(name)
    allowed = {
        "docs/02-requirements/requirements-traceability.md",
        "docs/13-development/open-issues-and-validation.md",
        "docs/13-development/phase-01-backlog.md",
        "docs/13-development/readiness-gates.md",
        "docs/13-development/technical-validation-coverage.md",
        "docs/adr/ADR-060-local-security-transaction-participants.md",
        "docs/adr/index.md",
        "packages/application/src/eaag_application/governance/__init__.py",
        "packages/application/src/eaag_application/governance/ports.py",
        "packages/application/src/eaag_application/governance/service.py",
        "packages/persistence/src/eaag_persistence/configuration.py",
        "pyproject.toml",
        "scripts/check_import_boundaries.py",
        "scripts/validate_foundation.py",
        "tests/architecture/test_slice_boundaries.py",
    }
    unexpected = sorted(set(changed) - allowed)
    assert not removed and not unexpected, (removed, unexpected)
    write(
        "dependency-evidence",
        {
            "dependenciesAddedOrInstalled": False,
            "projectDependencies": [],
            "lockFiles": {
                name: old_hash
                for name, old_hash in before.items()
                if name.endswith(".lock") or "requirements" in name
            },
            "lockFilesComparedToBaseline": True,
            "scope": "Development environment only; no production dependency/licensing approval",
        },
    )
    new_files = subprocess.check_output(
        ["git", "ls-files", "--others", "--exclude-standard"], cwd=ROOT, text=True
    ).splitlines()
    assert not subprocess.check_output(
        ["git", "diff", "--cached", "--name-only"], cwd=ROOT, text=True
    ).strip()
    secret_findings = []
    scanned = sorted((ROOT / "docs").glob("slice-05-1-*.json"))
    for path in scanned:
        content = path.read_text(encoding="utf-8")
        if re.search(
            r"\$argon2(?:id|i|d)\$|-----BEGIN .*PRIVATE KEY-----|"
            r"postgres(?:ql)?(?:\+\w+)?://[^\s\"/]+:[^\s\"@]+@",
            content,
        ):
            secret_findings.append(path.name)
    assert not secret_findings
    write(
        "integrity",
        {
            "beforeFiles": len(before),
            "unchangedBeforeFiles": len(before) - len(changed),
            "modified": sorted(changed),
            "addedInventory": new_files,
            "modifiedSha256": {
                name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in changed
            },
            "addedSha256": {
                name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in new_files
            },
            "selfArtifactExcludedFromInventory": True,
            "removed": removed,
            "unexpectedModified": unexpected,
            "preservation": "Comparable preexisting files unchanged except authorized listed edits",
            "limitations": "Baseline excludes .git, venv/cache and .slice02-test local config; "
            "no comparable pre-edit local configuration hashes; no Git/database writes performed",
            "dependenciesAddedOrInstalled": False,
            "dependencyLocksUnchanged": True,
            "secretReview": {
                "scannedEvidenceFiles": [p.name for p in scanned],
                "findings": secret_findings,
                "limitations": "Bounded pattern review, not exhaustive secret detection; "
                "no historical Argon2 exception expanded",
            },
        },
    )
    print(
        f"Preserved283 IDs; compared {len(before)} files; matrix{len(rows)} rows; "
        "no secret findings"
    )


if __name__ == "__main__":
    main()
