"""Aggregate H04 Owner evidence into a machine-readable acceptance matrix.

Never issues engineering acceptance. Missing evidence is classified as
NOT_EXECUTED, never PASS. Historical Owner evidence remains candidate-bound and
is never relabeled as fp005_008 execution evidence.
"""

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _default_dir(name):
    return Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode" / name


def verify_candidate(manifest_path):
    manifest_path = Path(manifest_path)
    detached = manifest_path.with_suffix(".sha256")
    if not detached.is_file():
        raise RuntimeError("CANDIDATE_DETACHED_SHA256_MISSING")
    candidate_sha = _sha(manifest_path)
    if detached.read_text(encoding="ascii").split()[0] != candidate_sha:
        raise RuntimeError("CANDIDATE_DETACHED_SHA256_MISMATCH")
    manifest = json.loads(manifest_path.read_bytes())
    for row in manifest.get("proposedPublication", []):
        if not row.get("sha256"):
            continue
        path = (ROOT / row["path"]).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file():
            raise RuntimeError("CANDIDATE_BINDING_MISSING")
        if _sha(path) != row["sha256"]:
            raise RuntimeError("CANDIDATE_SOURCE_MISMATCH")
    for key in ("protectedPreservationBindings", "exclusions"):
        for row in manifest.get(key, []):
            path = (ROOT / row["path"]).resolve()
            digest = row.get("workingSha256") or row.get("sha256")
            if not path.is_relative_to(ROOT) or not path.is_file() or _sha(path) != digest:
                raise RuntimeError("PROTECTED_OR_EXCLUSION_MISMATCH")
    for name in ("fp005_004", "fp005_005"):
        repair = json.loads(
            (ROOT / f"docs/migration-repairs/{name}/repair-record.json").read_bytes()
        )
        if _sha(ROOT / repair["originalSql"]) != repair["sqlBeforeSha256"]:
            raise RuntimeError("MIGRATION_REPAIR_ORIGINAL_MISMATCH")
        if _sha(ROOT / repair["sqlPath"]) != repair["sqlAfterSha256"]:
            raise RuntimeError("MIGRATION_REPAIR_SQL_MISMATCH")
    if subprocess.check_output(
        ["git", "diff", "--cached", "--name-only"], cwd=ROOT, text=True,
    ).strip():
        raise RuntimeError("STAGED_INDEX_NOT_EMPTY")
    return candidate_sha


def _record(path, *, current_candidate, required=True, extra_check=None):
    path = Path(path)
    if not path.is_file():
        return {
            "path": str(path), "present": False, "sha256": None,
            "exitCode": None, "candidateSha256": None,
            "status": "NOT_EXECUTED", "limitations": ["evidence file absent"],
        }
    raw = path.read_bytes()
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError):
        value = None
    exit_code = value.get("exitCode") if isinstance(value, dict) else None
    candidate = (
        value.get("currentCandidateSha256") or value.get("candidateSha256")
        if isinstance(value, dict) else None
    )
    if candidate != current_candidate:
        return {
            "path": str(path), "present": True,
            "sha256": hashlib.sha256(raw).hexdigest(), "exitCode": exit_code,
            "candidateSha256": candidate, "status": "BLOCKED",
            "limitations": ["evidence is not bound to the current candidate"],
        }
    if extra_check is not None and isinstance(value, dict):
        ok = bool(extra_check(value))
    else:
        ok = exit_code == 0 or (
            isinstance(value, dict) and str(
                value.get("status", "")
            ).endswith(("PASSED", "PRESERVED", "VERIFIED"))
        )
    return {
        "path": str(path), "present": True, "sha256": hashlib.sha256(raw).hexdigest(),
        "exitCode": exit_code, "candidateSha256": candidate,
        "status": "PASS" if ok else "FAIL",
        "limitations": [] if ok else ["evidence present but did not satisfy contract"],
    }


def _source_contract(requirement, files, *, evidence_key, evidence_records):
    record = evidence_records[evidence_key]
    return {
        "id": requirement["id"],
        "authoritativeContract": requirement["contract"],
        "sourceImplementation": [entry["path"] for entry in requirement["sources"]],
        "sourceHashes": {
            entry["path"]: (
                _sha(ROOT / entry["path"]) if (ROOT / entry["path"]).is_file() else None
            )
            for entry in requirement["sources"]
        },
        "requiredEnvironment": requirement["environment"],
        "requiredLedger": requirement["ledger"],
        "requiredEvidence": requirement["requiredEvidence"],
        "executionStatus": record["status"],
        "evidence": record,
        "classification": (
            "PASS" if record["status"] == "PASS"
            else "FAIL" if record["status"] == "FAIL"
            else "NOT_EXECUTED"
        ),
        "candidateBinding": record.get("candidateSha256"),
        "remainingLimitations": requirement["limitations"] + record["limitations"],
    }


def aggregate(*, candidate_manifest, output_dir, evidence_dirs):
    candidate_sha = verify_candidate(candidate_manifest)
    directories = {key: Path(value) for key, value in evidence_dirs.items()}
    final_dir = directories["final"]
    capacity_dir = directories["capacity"]
    fp004_dir = directories["fp004"]
    retained_dir = directories["retained"]
    resume_dir = directories["resume"]
    owner_dir = directories.get("owner", resume_dir)

    def clean_ok(value):
        verification = value.get("verification", {})
        return (
            value.get("exitCode") == 0
            and verification.get("verified") is True
            and verification.get("ledger") == ["fp005_008"]
            and value.get("fixtureManifestAbsentAfter") is True
        )

    def fp004_ok(value):
        return (
            value.get("exitCode") == 0
            and value.get("passedCountMatched") is True
            and len(value.get("testIdentities", [])) == 19
            and value.get("expectedCount") == 19
        )

    evidence_records = {
        "cleanInstall": _record(
            final_dir / "clean-install-results.json",
            current_candidate=candidate_sha, extra_check=clean_ok,
        ),
        "cleanPreserve": _record(
            final_dir / "clean-install-evidence.json",
            current_candidate=candidate_sha,
            extra_check=lambda value: value.get("verification", {}).get("verified") is True,
        ),
        "fp004Preservation": _record(
            fp004_dir / "fp004-preservation-results.json",
            current_candidate=candidate_sha, extra_check=fp004_ok,
        ),
        "historicalCapacity": _record(
            capacity_dir / "historical-capacity-results.json",
            current_candidate=candidate_sha,
            extra_check=lambda value: value.get("exitCode") == 0,
        ),
        "capacityMigration": _record(
            capacity_dir / "capacity-migration-validation-results.json",
            current_candidate=candidate_sha,
            extra_check=lambda value: value.get("exitCode") == 0,
        ),
        "capacityMigrationStep": _record(
            capacity_dir / "capacity-migration-results.json",
            current_candidate=candidate_sha,
            extra_check=lambda value: value.get("historicalPrefixPreserved") is True,
        ),
        "organizationCapacity": _record(
            capacity_dir / "organization-capacity-results.json",
            current_candidate=candidate_sha,
            extra_check=lambda value: value.get("exitCode") == 0,
        ),
        "retainedMigration": _record(
            retained_dir / "retained-migration-results.json",
            current_candidate=candidate_sha,
            extra_check=lambda value: (
                value.get("historicalPrefixPreserved") is True
                and value.get("ledgerAfter") == ["fp005_008"]
            ),
        ),
        "retainedQuality": _record(
            owner_dir / "stage-a-results.json",
            current_candidate=candidate_sha,
            extra_check=lambda value: str(value.get("status", "")).endswith("PASSED"),
        ),
        "retainedSecurity": _record(
            owner_dir / "stage-security-results.json",
            current_candidate=candidate_sha,
            extra_check=lambda value: str(value.get("status", "")).endswith("PASSED"),
        ),
        "retainedStageC": _record(
            owner_dir / "stage-c-results.json",
            current_candidate=candidate_sha,
            extra_check=lambda value: "PASSED" in str(value.get("status", "")),
        ),
        "bootstrapPreflight": _record(
            Path(output_dir) / "bootstrap-preflight-results.json",
            current_candidate=candidate_sha,
            extra_check=lambda value: (
                value.get("exitCode") == 0
                and value.get("status") == "H04_BOOTSTRAP_PREFLIGHT_PASS"
                and value.get("classification") == "BOOTSTRAP_READY"
                and value.get("databaseDockerMigrationAccess") is False
                and value.get("operationalExecutionPerformed") is False
            ),
        ),
    }

    capacity_file = ROOT / (
        "infrastructure/database/migrations/versions/"
        "fp005_008_platform_audit_capacity.sql"
    )
    capacity_wrapper = capacity_file.with_suffix(".py")
    audit_source = [
        {"path": "infrastructure/database/migrations/versions/"
                 "fp005_008_platform_audit_capacity.sql"},
        {"path": "infrastructure/database/migrations/versions/"
                 "fp005_008_platform_audit_capacity.py"},
        {"path": "packages/persistence/src/eaag_persistence/platform_audit.py"},
        {"path": "packages/persistence/src/eaag_persistence/platform_history.py"},
        {"path": "packages/persistence/src/eaag_persistence/fp004_identity.py"},
        {"path": "packages/persistence/src/eaag_persistence/fp005_audit.py"},
        {"path": "packages/persistence/src/eaag_persistence/fp005_target.py"},
        {"path": "packages/persistence/src/eaag_persistence/fp004_final_target.py"},
        {"path": "packages/persistence/src/eaag_persistence/fp004_final_configuration.py"},
        {"path": "scripts/fp005_migration_adapter.py"},
        {"path": "scripts/fp004_migration_adapter.py"},
        {"path": "scripts/fp005_final_lab.py"},
        {"path": "scripts/fp004_final_lab.py"},
        {"path": "scripts/fp005_capacity_validation.py"},
    ]
    audit_cap_requirements = [
        ("AUD-CAP-01", "No permanent lifetime ceiling", "cleanInstall", "fp005_008"),
        ("AUD-CAP-02", "Bounded deterministic paginated history", "cleanInstall", "fp005_008"),
        ("AUD-CAP-03", "Incremental full chain verification", "capacityMigration", "fp005_008"),
        ("AUD-CAP-04", "Authoritative chain head under concurrency",
         "capacityMigration", "fp005_008"),
        ("AUD-CAP-05", "Atomic business/approval/intent/audit/outbox", "cleanInstall", "fp005_008"),
        ("AUD-CAP-06", "Identity and Management compatibility", "cleanInstall", "fp005_008"),
        ("AUD-CAP-07", "Historical preservation across migration",
         "capacityMigrationStep", "fp005_008"),
        ("AUD-CAP-08", "Concurrency/serialization/retry fail-closed", "cleanInstall", "fp005_008"),
        ("AUD-CAP-09", "Fail-closed resource/integrity failure", "capacityMigration", "fp005_008"),
        ("AUD-CAP-10", "Operation beyond 4096 events", "capacityMigration", "fp005_008"),
        ("AUD-CAP-11", "Bounded verification memory", "capacityMigration", "fp005_008"),
        ("AUD-CAP-12", "Organization backpressure preservation",
         "organizationCapacity", "fp005_008"),
    ]
    criteria = []
    for identifier, summary, evidence_key, ledger in audit_cap_requirements:
        criteria.append(_source_contract({
            "id": identifier,
            "contract": f"{summary} (S06-AD-058..065)",
            "sources": audit_source,
            "environment": "Independent FP005 final/capacity isolated target",
            "ledger": ledger,
            "requiredEvidence": [evidence_records[evidence_key]["path"]],
            "limitations": [
                "Source prepared; Owner execution and formal acceptance remain pending.",
            ],
        }, audit_source, evidence_key=evidence_key, evidence_records=evidence_records))

    cap_sources = audit_source + [
        {"path": "tests/final_lab/test_fp005_capacity.py"},
        {"path": "tests/final_lab/test_fp005_historical_capacity.py"},
        {"path": "tests/final_lab/test_fp005_post_capacity.py"},
        {"path": "docs/13-development/fp-005-s06-cap-validation-matrix.md"},
    ]
    for number in range(1, 21):
        identifier = f"CAP-{number:02d}"
        if number == 19:
            keys = ["organizationCapacity", "historicalCapacity", "capacityMigration"]
            statuses = [evidence_records[key]["status"] for key in keys]
            combined = {
                "path": ", ".join(evidence_records[key]["path"] for key in keys),
                "present": all(evidence_records[key]["present"] for key in keys),
                "status": (
                    "PASS" if all(status == "PASS" for status in statuses)
                    else "FAIL" if "FAIL" in statuses else "NOT_EXECUTED"
                ),
                "exitCode": 0 if all(status == "PASS" for status in statuses) else None,
                "candidateSha256": None, "sha256": None, "limitations": [],
            }
            evidence_entry = combined
        else:
            key = "cleanInstall"
            evidence_entry = evidence_records[key]
        criteria.append(_source_contract({
            "id": identifier,
            "contract": "FP005-S06 CAP-01..20 security/capability acceptance",
            "sources": cap_sources,
            "environment": "Retained/independent isolated FP005 PostgreSQL targets",
            "ledger": "fp005_007_historical_or_fp005_008_current",
            "requiredEvidence": [evidence_entry["path"]],
            "limitations": [
                "Historical evidence is not relabeled as fp005_008 execution evidence.",
            ],
        }, cap_sources, evidence_key=(
            "organizationCapacity" if False else "cleanInstall"
        ), evidence_records={**evidence_records, "cleanInstall": evidence_entry}))

    criteria.extend([
        _source_contract({
            "id": "S06-AD-058..065",
            "contract": "Owner H04 decisions registered and bounded source changes bound",
            "sources": [
                {"path": "docs/13-development/fp-005-s06-audit-decisions.md"},
                {"path": "docs/13-development/fp-005-s06-migration-adapter-equivalence.md"},
            ],
            "environment": "Source/static",
            "ledger": "fp005_007_historical_and_fp005_008_source",
            "requiredEvidence": [
                "docs/13-development/fp-005-s06-audit-decisions.md",
                "docs/13-development/fp-005-s06-migration-adapter-equivalence.md",
            ],
            "limitations": ["Source contracts; no operational execution."],
        }, audit_source, evidence_key="cleanPreserve", evidence_records=evidence_records),
        _source_contract({
            "id": "MIGRATION-ADAPTER-EQUIVALENCE",
            "contract": "Verified target-profile-aware adapter equivalence",
            "sources": [
                {"path": "scripts/fp005_migration_adapter.py"},
                {"path": "scripts/fp004_migration_adapter.py"},
                {"path": "docs/13-development/fp-005-s06-migration-adapter-equivalence.md"},
            ],
            "environment": "Independent FP005 final, FP004 final and capacity targets",
            "ledger": "fp005_007/fp004_002/fp005_008",
            "requiredEvidence": ["final/clean-install-results.json"],
            "limitations": ["Owner execution required."],
        }, audit_source, evidence_key="cleanInstall", evidence_records=evidence_records),
        _source_contract({
            "id": "FP004-19-PRESERVATION",
            "contract": "All 19 original FP004 PostgreSQL contract tests preserved",
            "sources": [
                {"path": "tests/fp004/test_persistence_contract.py"},
                {"path": "scripts/fp004_final_lab.py"},
                {"path": "packages/persistence/src/eaag_persistence/fp004_final_target.py"},
            ],
            "environment": "Independent FP004 final target",
            "ledger": "fp004_002",
            "requiredEvidence": ["fp004/fp004-preservation-results.json"],
            "limitations": ["19 tests must execute; unexecuted is not PASS."],
        }, audit_source, evidence_key="fp004Preservation", evidence_records=evidence_records),
        _source_contract({
            "id": "RET-01..RET-08",
            "contract": "Retained lab migration preservation and validation",
            "sources": [
                {"path": "scripts/fp005_retained_migration.py"},
                {"path": "scripts/fp005_owner_validation.py"},
            ],
            "environment": "Retained cluster 7720300443366457382 only after authorization",
            "ledger": "fp005_007 -> fp005_008",
            "requiredEvidence": [
                "retained/retained-migration-results.json",
                "resume/stage-a-results.json",
            ],
            "limitations": ["No reset/reconstruction; migration-only prefix required."],
        }, audit_source, evidence_key="retainedMigration", evidence_records=evidence_records),
        _source_contract({
            "id": "SEC-01-COMPATIBILITY",
            "contract": "SEC-01 canonical Initial Administration/Identity/Management semantics",
            "sources": cap_sources,
            "environment": "Retained and independent FP005 targets",
            "ledger": "fp005_008",
            "requiredEvidence": ["final/clean-install-results.json"],
            "limitations": ["Requires Owner execution of full lab/security suites."],
        }, audit_source, evidence_key="cleanInstall", evidence_records=evidence_records),
        _source_contract({
            "id": "BOOTSTRAP-PREFLIGHT",
            "contract": "Centralized validation bootstrap preflight (non-operational)",
            "sources": [
                {"path": "scripts/fp005_bootstrap.py"},
                {"path": "scripts/fp005_h04_bootstrap_preflight.py"},
                {"path": "scripts/fp005_h04_owner_validation.ps1"},
            ],
            "environment": "Source/static non-operational",
            "ledger": "n/a",
            "requiredEvidence": [
                str(Path(output_dir) / "bootstrap-preflight-results.json"),
            ],
            "limitations": [
                "Bootstrap readiness is prerequisite evidence, never product acceptance.",
            ],
        }, audit_source, evidence_key="bootstrapPreflight",
            evidence_records=evidence_records),
        {
            "id": "CANDIDATE-INTEGRITY",
            "authoritativeContract": "Candidate manifest/detached hash/source integrity",
            "sourceImplementation": ["docs/fp005-publication-candidate.json"],
            "sourceHashes": {"docs/fp005-publication-candidate.json": candidate_sha},
            "requiredEnvironment": "Source/static",
            "requiredLedger": "n/a",
            "requiredEvidence": ["candidate detached SHA256"],
            "executionStatus": "PASS",
            "evidence": {"present": True, "status": "PASS"},
            "classification": "PASS",
            "candidateBinding": candidate_sha,
            "remainingLimitations": ["Local hashes are provenance, not external attestation."],
        },
    ])
    for gate, key in (
        ("focused-source", "retainedQuality"),
        ("focused-security", "retainedSecurity"),
        ("capability", "retainedQuality"),
        ("retained-lab-repeatability", "retainedSecurity"),
        ("offline-regression", "retainedStageC"),
        ("actual-postgresql-regression", "retainedStageC"),
        ("ruff", "retainedStageC"),
        ("architecture", "retainedStageC"),
        ("foundation", "retainedStageC"),
        ("dependency-validation-pip-check", "retainedStageC"),
        ("migration-graph", "retainedStageC"),
        ("source-integrity", "retainedQuality"),
        ("evidence-bound-resume", "retainedQuality"),
    ):
        evidence_entry = evidence_records[key]
        criteria.append(_source_contract({
            "id": "GATE-" + gate.upper(),
            "contract": "Required Owner validation quality gate: " + gate,
            "sources": [
                {"path": "scripts/fp005_owner_validation.py"},
                {"path": "scripts/fp005_validation_resume.py"},
            ],
            "environment": "Retained isolated lab and offline tooling",
            "ledger": "fp005_008_expected",
            "requiredEvidence": [evidence_entry["path"]],
            "limitations": ["Unexecuted gates are NOT_EXECUTED, never PASS."],
        }, audit_source, evidence_key=key, evidence_records=evidence_records))
    acceptance_doc = ROOT / "docs/fp-005-acceptance-criteria.md"
    if acceptance_doc.is_file():
        for number in range(1, 56):
            identifier = f"A{number:02d}"
            criteria.append(_source_contract({
                "id": identifier,
                "contract": "FP-005 authoritative acceptance criterion A" + f"{number:02d}",
                "sources": [{"path": "docs/fp-005-acceptance-criteria.md"}],
                "environment": "Owner validation gates",
                "ledger": "fp005_008_expected",
                "requiredEvidence": ["final/clean-install-results.json"],
                "limitations": ["Unified FP005 acceptance remains pending Owner."],
            }, audit_source, evidence_key="cleanInstall", evidence_records=evidence_records))
    unresolved = sorted({
        record["path"] for record in evidence_records.values() if not record["present"]
    })
    matrix = {
        "status": "H04_ACCEPTANCE_MATRIX_GENERATED_PENDING_OWNER_ACCEPTANCE",
        "candidateSha256": candidate_sha,
        "formalAcceptanceIssued": False,
        "productionAllowed": False,
        "historicalEvidenceNeverRelabeled": True,
        "acceptanceMatrix": {
            "GateA": "BLOCKED", "Production": "DISABLED",
            "S07": "NOT_STARTED", "S08": "NOT_STARTED", "FP006": "NOT_STARTED",
            "S06": "PENDING_OWNER_VALIDATION",
        },
        "evidence": evidence_records,
        "criteria": criteria,
        "unresolved": unresolved,
        "requiredOwnerEvidence": [
            "Sanitized candidate-bound bootstrap preflight evidence",
            "Retained migration evidence on cluster 7720300443366457382",
            "Full SECURITY -> A -> C validation on current candidate/ledger",
            "Independent FP005 clean-install verification + tests",
            "Independent FP004 19-test preservation",
            "Historical and post-migration capacity validation",
            "Organization 1024 boundary validation",
        ],
        "sourceHashes": {
            "fp005_008_sql": _sha(capacity_file) if capacity_file.is_file() else None,
            "fp005_008_wrapper": (
                _sha(capacity_wrapper) if capacity_wrapper.is_file() else None
            ),
        },
    }
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "final-acceptance-matrix.json"
    if path.exists():
        path.rename(directory / f"final-acceptance-matrix-{uuid4().hex}.json")
    path.write_text(json.dumps(matrix, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return {
        "status": matrix["status"], "evidence": str(path),
        "candidateSha256": candidate_sha, "formalAcceptanceIssued": False,
        "unresolvedCount": len(unresolved),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--candidate-manifest",
        default=str(ROOT / "docs/fp005-publication-candidate.json"),
    )
    parser.add_argument(
        "--output-dir", default=str(_default_dir("fp005-h04-evidence")),
    )
    parser.add_argument(
        "--resume-evidence-dir", default=str(_default_dir("fp005-resume-evidence")),
    )
    parser.add_argument(
        "--final-evidence-dir", default=str(_default_dir("fp005-final-evidence")),
    )
    parser.add_argument(
        "--capacity-evidence-dir", default=str(_default_dir("fp005-capacity-evidence")),
    )
    parser.add_argument(
        "--fp004-evidence-dir", default=str(_default_dir("fp005-final-evidence")),
    )
    parser.add_argument(
        "--retained-evidence-dir",
        default=str(_default_dir("fp005-retained-migration-evidence")),
    )
    parser.add_argument(
        "--owner-evidence-dir",
        default=str(_default_dir("fp005-owner-repair-evidence")),
    )
    parser.add_argument("--verify-candidate", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.verify_candidate:
            print(json.dumps({
                "status": "CANDIDATE_INTEGRITY_PASS",
                "candidateSha256": verify_candidate(args.candidate_manifest),
            }))
            return 0
        result = aggregate(
            candidate_manifest=args.candidate_manifest,
            output_dir=args.output_dir,
            evidence_dirs={
                "resume": args.resume_evidence_dir,
                "final": args.final_evidence_dir,
                "capacity": args.capacity_evidence_dir,
                "fp004": args.fp004_evidence_dir,
                "retained": args.retained_evidence_dir,
                "owner": args.owner_evidence_dir,
            },
        )
    except Exception as error:
        print(json.dumps({
            "status": "AGGREGATION_FAILED", "reason": type(error).__name__,
            "formalAcceptanceIssued": False,
        }))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
