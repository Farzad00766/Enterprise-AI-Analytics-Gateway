"""Engineering-only verification and tamper detection for IAM P01 sealed evidence.

This tool is deliberately separate from the official Owner acceptance workflow.
It verifies the hash-only seal created by the isolated Owner lifecycle stage and
demonstrates that a byte modification inside an isolated copy is rejected. It
never modifies the preserved target or its evidence, never reads credentials,
and never claims Owner acceptance or Production authority.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

PINNED_REVISION = "acc01_008"
SEAL_SCHEMA = "iam-p01-isolated-sealed-evidence-v2"
VERIFICATION_SCHEMA = "iam-p01-engineering-seal-verification-v1"
RUN_TOP_LEVEL_ALLOWED = {
    "ownership.json", "attestation.json", "fixtures.json", "audit-review.json",
    "runtime-process.json", "runtime-process.log", "restart-validation.json",
    "external-evidence.json", "preparation-diagnostics.json", "upgrade-diagnostics.json",
    "permission-validation.json", "authorization-contracts.json",
    "authorization-catalog-diagnostics.json", "h08-validation-stages.json",
}
EXTERNAL_STAGE_FILES = {
    "PostgreSQL": {"report.json", "postgresql-validation.json"},
    "DurableHTTP": {"report.json", "durable-http.json"},
    "Browser": {"report.json", "browser-journeys.json"},
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _approved_temp_root() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise SystemExit("Seal verification refused: LOCALAPPDATA unavailable.")
    return (Path(local) / "Temp" / "opencode").resolve()


def _safe_under(path: Path, parent: Path) -> bool:
    try:
        return path.resolve().is_relative_to(parent.resolve())
    except (OSError, ValueError):
        return False


def _verify_manifest(
    manifest: dict,
    *,
    run_directory: Path,
    allowed_external_root: Path,
    expected_run_id: str | None = None,
) -> list[str]:
    errors: list[str] = []
    if manifest.get("schemaVersion") != SEAL_SCHEMA:
        errors.append("seal.schema-version")
    if not isinstance(manifest.get("files"), list) or not manifest["files"]:
        errors.append("seal.files-missing")
        return errors
    if not isinstance(manifest.get("secretExclusion"), dict):
        errors.append("seal.secret-exclusion-missing")
    else:
        exclusion = manifest["secretExclusion"]
        if (exclusion.get("credentialsDirectoryExcluded") is not True
                or exclusion.get("credentialFilesExcluded") is not True
                or exclusion.get("cookiesTokensPasswordsIncluded") is not False):
            errors.append("seal.secret-exclusion-contract")
    seen: set[tuple[str, str, str]] = set()
    external_stages: dict[str, set[str]] = {}
    for entry in manifest["files"]:
        if not isinstance(entry, dict):
            errors.append("seal.file-entry-shape")
            continue
        source = entry.get("source")
        name = entry.get("name")
        if source == "run-directory":
            if not isinstance(name, str) or name not in RUN_TOP_LEVEL_ALLOWED:
                errors.append("seal.run-file-unexpected")
                continue
            path = run_directory / name
            stage = "run"
        elif source == "external":
            stage = entry.get("stage")
            directory = entry.get("directory")
            if (not isinstance(stage, str) or stage not in EXTERNAL_STAGE_FILES
                    or not isinstance(directory, str) or not isinstance(name, str)
                    or name not in EXTERNAL_STAGE_FILES[stage]):
                errors.append("seal.external-file-unexpected")
                continue
            external_dir = Path(directory)
            if not external_dir.is_absolute() or not _safe_under(external_dir, allowed_external_root):
                errors.append("seal.external-directory-outside-approved-root")
                continue
            if not external_dir.is_dir() or external_dir.is_symlink():
                errors.append("seal.external-directory-missing")
                continue
            path = external_dir / name
            external_stages.setdefault(stage, set()).add(name)
        else:
            errors.append("seal.source-unexpected")
            continue
        key = (source, str(stage), str(name))
        if key in seen:
            errors.append("seal.duplicate-entry")
            continue
        seen.add(key)
        try:
            if not path.is_file() or path.is_symlink():
                errors.append(f"seal.file-missing:{source}:{stage}:{name}")
                continue
            data = path.read_bytes()
        except OSError:
            errors.append(f"seal.file-unreadable:{source}:{stage}:{name}")
            continue
        if type(entry.get("bytes")) is not int or len(data) != entry["bytes"]:
            errors.append(f"seal.size-mismatch:{source}:{stage}:{name}")
            continue
        if not isinstance(entry.get("sha256"), str) or hashlib.sha256(data).hexdigest() != entry["sha256"]:
            errors.append(f"seal.hash-mismatch:{source}:{stage}:{name}")
    for stage, expected in EXTERNAL_STAGE_FILES.items():
        if external_stages.get(stage) != expected:
            errors.append(f"seal.external-stage-incomplete:{stage}")
    if expected_run_id is not None:
        ownership_path = run_directory / "ownership.json"
        if not ownership_path.is_file() or ownership_path.is_symlink():
            errors.append("seal.ownership-missing")
        else:
            try:
                ownership = json.loads(ownership_path.read_text(encoding="utf-8"))
                if ownership.get("runId") != expected_run_id:
                    errors.append("seal.run-id-mismatch")
                if ownership.get("revision") != PINNED_REVISION:
                    errors.append("seal.revision-mismatch")
            except (ValueError, UnicodeError):
                errors.append("seal.ownership-invalid")
    return errors


def _sandbox_tamper_test(
    manifest: dict,
    *,
    sandbox: Path,
    approved_external_root: Path,
) -> dict:
    if sandbox.exists():
        raise SystemExit("Seal verification refused: fresh tamper sandbox path required.")
    sandbox.mkdir(parents=True)
    run_copy = sandbox / "run"
    run_copy.mkdir()
    external_copies: dict[tuple[str, str], Path] = {}
    entries = []
    for entry in manifest.get("files", []):
        source = entry.get("source")
        if source == "run-directory":
            source_path = Path(manifest["runDirectory"]) / entry["name"]
            target = run_copy / entry["name"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_path, target)
            entries.append({**entry, "source": "run-directory"})
        elif source == "external":
            stage = entry["stage"]
            source_dir = Path(entry["directory"])
            target_dir = sandbox / "external" / stage
            target_dir.mkdir(parents=True, exist_ok=True)
            target = target_dir / entry["name"]
            shutil.copy2(source_dir / entry["name"], target)
            external_copies[(stage, entry["name"])] = target
            entries.append({**entry, "directory": str(target_dir)})
        else:
            raise SystemExit("Seal verification refused: invalid seal entry.")
    copied_manifest = {
        **manifest,
        "runDirectory": str(run_copy),
        "files": entries,
    }
    clean_errors = _verify_manifest(
        copied_manifest,
        run_directory=run_copy,
        allowed_external_root=sandbox,
    )
    # Tamper a byte in an isolated external artifact and rerun the same verifier.
    tamper_target = external_copies.get(("Browser", "browser-journeys.json"))
    if tamper_target is None or not tamper_target.is_file():
        raise SystemExit("Seal verification refused: browser evidence missing for tamper test.")
    data = bytearray(tamper_target.read_bytes())
    data[0] = (data[0] + 1) % 256
    tamper_target.write_bytes(bytes(data))
    tampered_errors = _verify_manifest(
        copied_manifest,
        run_directory=run_copy,
        allowed_external_root=sandbox,
    )
    return {
        "sandbox": str(sandbox),
        "cleanCopyVerified": clean_errors == [],
        "cleanCopyErrors": clean_errors,
        "tamperedCopyRejected": any(
            error.startswith("seal.hash-mismatch:external:Browser:browser-journeys.json")
            for error in tampered_errors
        ),
        "tamperedCopyErrors": tampered_errors,
        "tamperedArtifact": "Browser/browser-journeys.json",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engineering-only", action="store_true", required=True)
    parser.add_argument("--directory", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--tamper-sandbox")
    args = parser.parse_args()
    run_directory = Path(args.directory).resolve()
    output = Path(args.output).resolve()
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        raise SystemExit("Seal verification refused: fresh output path required.")
    approved_root = _approved_temp_root()
    if not _safe_under(run_directory, approved_root):
        raise SystemExit("Seal verification refused: run directory outside approved temp root.")
    seal_path = run_directory / "sealed-evidence.json"
    if not seal_path.is_file() or seal_path.is_symlink():
        raise SystemExit("Seal verification refused: sealed-evidence.json missing.")
    try:
        manifest = json.loads(seal_path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeError):
        raise SystemExit("Seal verification refused: sealed-evidence.json invalid.") from None
    if not isinstance(manifest, dict):
        raise SystemExit("Seal verification refused: sealed-evidence.json not an object.")
    run_id = None
    ownership_path = run_directory / "ownership.json"
    if ownership_path.is_file() and not ownership_path.is_symlink():
        ownership = json.loads(ownership_path.read_text(encoding="utf-8"))
        run_id = ownership.get("runId")
    errors = _verify_manifest(
        manifest,
        run_directory=run_directory,
        allowed_external_root=approved_root,
        expected_run_id=run_id,
    )
    tamper_report = None
    if args.tamper_sandbox:
        sandbox = Path(args.tamper_sandbox).resolve()
        if not _safe_under(sandbox, output.parent):
            raise SystemExit("Seal verification refused: tamper sandbox must stay beside output evidence.")
        tamper_report = _sandbox_tamper_test(
            manifest, sandbox=sandbox, approved_external_root=approved_root,
        )
    passed = not errors and (tamper_report is None or (
        tamper_report["cleanCopyVerified"] and tamper_report["tamperedCopyRejected"]
    ))
    document = {
        "schemaVersion": VERIFICATION_SCHEMA,
        "status": "passed" if passed else "failed",
        "runId": run_id,
        "sealedEvidencePath": str(seal_path),
        "sealedEvidenceSha256": _sha256(seal_path),
        "verifiedFileCount": len(manifest.get("files", [])) if isinstance(manifest.get("files"), list) else 0,
        "errors": errors,
        "tamperDetection": tamper_report,
        "engineeringOnly": True,
        "syntheticCredentialsOnly": True,
        "ownerAcceptanceGranted": False,
        "productionAllowed": False,
        "runtimeAcceptanceGranted": False,
    }
    output.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(document, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
