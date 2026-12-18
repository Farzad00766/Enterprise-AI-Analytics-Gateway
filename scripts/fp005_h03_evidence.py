"""Aggregate sanitized H03 evidence into an acceptance matrix; never accept S06."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def _default_output():
    return Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode/fp005-h03-evidence"


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _record(path, *, classification):
    path = Path(path)
    if not path.is_file():
        return {
            "path": str(path), "present": False, "sha256": None,
            "classification": classification, "status": "NOT_PRESENT",
        }
    raw = path.read_bytes()
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError):
        payload = None
    status = None
    candidate = None
    if isinstance(payload, dict):
        status = payload.get("status") or payload.get("stage") or payload.get("classification")
        candidate = payload.get("currentCandidateSha256") or payload.get("candidateSha256")
    return {
        "path": str(path), "present": True,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "candidateSha256": candidate, "status": status,
        "classification": classification,
    }


def aggregate(*, candidate_manifest, output_dir, evidence_dirs):
    manifest_path = Path(candidate_manifest)
    detached = manifest_path.with_suffix(".sha256")
    candidate_sha = _sha(manifest_path)
    if not detached.is_file() or detached.read_text(encoding="ascii").split()[0] != candidate_sha:
        raise RuntimeError("CANDIDATE_DETACHED_SHA256_MISMATCH")
    manifest = json.loads(manifest_path.read_bytes())
    for row in manifest.get("proposedPublication", []):
        if row.get("sha256"):
            file_path = (ROOT / row["path"]).resolve()
            if not file_path.is_relative_to(ROOT) or _sha(file_path) != row["sha256"]:
                raise RuntimeError("CANDIDATE_SOURCE_MISMATCH")
    directories = {key: Path(value) for key, value in evidence_dirs.items()}
    filters = {
        "resumePlan": (directories.get("resume", Path(".")) / "resume-plan-results.json",
                       "REUSED_OR_PLANNED"),
        "resumeResult": (directories.get("resume", Path(".")) / "stage-resume-results.json",
                         "NEW_EXECUTION_OR_REUSED_PLAN"),
        "foundation": (directories.get("resume", Path(".")) / "foundation-results.json",
                       "NEW_EXECUTION"),
        "cleanInstall": (directories.get("final", Path(".")) / "clean-install-results.json",
                         "NEW_EXECUTION"),
        "fp004Preservation": (
            directories.get("final", Path(".")) / "fp004-preservation-results.json",
            "NEW_EXECUTION",
        ),
        "capacity": (directories.get("final", Path(".")) / "capacity-results.json",
                     "NEW_EXECUTION_DESTRUCTIVE_ISOLATED"),
        "architectureDecision": (
            ROOT / "docs/13-development/fp-005-s06-platform-audit-capacity-architecture.md",
            "ARCHITECTURE_PROPOSAL_PENDING_OWNER_APPROVAL",
        ),
        "decisionRegister": (
            ROOT / "docs/13-development/fp-005-s06-audit-decisions.md",
            "OWNER_DECISION_REGISTER",
        ),
    }
    records = {
        name: _record(path, classification=classification)
        for name, (path, classification) in filters.items()
    }
    unresolved = []
    for name, record in records.items():
        if not record["present"]:
            unresolved.append(f"MISSING_EVIDENCE:{name}")
    unresolved.extend([
        "GATE_A_REMAINS_BLOCKED",
        "PRODUCTION_REMAINS_DISABLED",
        "S07_NOT_STARTED",
        "S08_NOT_STARTED",
        "FP006_NOT_STARTED",
        "PLATFORM_AUDIT_CAPACITY_ARCHITECTURE_REQUIRES_OWNER_APPROVAL",
        "FP004_FINAL_TARGET_AUTHORIZATION_MAY_BE_REQUIRED",
    ])
    matrix = {
        "status": "EVIDENCE_AGGREGATED_PENDING_OWNER_ACCEPTANCE",
        "candidateSha256": candidate_sha,
        "formalAcceptanceIssued": False,
        "productionAllowed": False,
        "historicalEvidenceNeverRelabeled": True,
        "evidence": records,
        "unresolved": sorted(set(unresolved)),
        "acceptanceMatrix": {
            "GateA": "BLOCKED", "Production": "DISABLED", "S07": "NOT_STARTED",
            "S08": "NOT_STARTED", "FP006": "NOT_STARTED",
            "S06": "PENDING_OWNER_VALIDATION_AND_ARCHITECTURE_DECISION",
        },
    }
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "final-acceptance-matrix.json"
    if path.exists():
        path.rename(directory / f"final-acceptance-matrix-{uuid4().hex}.json")
    path.write_text(json.dumps(matrix, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return {"status": matrix["status"], "evidence": str(path),
            "candidateSha256": candidate_sha, "formalAcceptanceIssued": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current-manifest", default=str(
        ROOT / "docs/fp005-publication-candidate.json"))
    parser.add_argument("--output-dir", default=str(_default_output()))
    parser.add_argument("--resume-evidence-dir", default=str(
        Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode/fp005-resume-evidence"))
    parser.add_argument("--final-evidence-dir", default=str(
        Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode/fp005-final-evidence"))
    args = parser.parse_args(argv)
    try:
        result = aggregate(
            candidate_manifest=args.current_manifest, output_dir=args.output_dir,
            evidence_dirs={
                "resume": args.resume_evidence_dir, "final": args.final_evidence_dir,
            },
        )
    except Exception as error:
        print(json.dumps({"status": "AGGREGATION_FAILED",
                          "reason": type(error).__name__, "formalAcceptanceIssued": False}))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
