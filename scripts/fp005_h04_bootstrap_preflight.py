"""Non-operational H04 bootstrap preflight with sanitized machine-readable evidence.

Verifies the pinned interpreter, deterministic authorized source roots, package/
tooling origins, declared external dependencies, entry-point readiness and the
dynamic capability loader. It never invokes Docker, PostgreSQL, migrations,
tests or foundation validators and never writes inside the repository.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path
from uuid import uuid4

import fp005_bootstrap
from fp005_bootstrap_diagnostics import STEPS, exception_diagnostic, run_step

ROOT = fp005_bootstrap.ROOT
EXPECTED_INTERPRETER_RELATIVE = ".venv-fp005/Scripts/python.exe"
EXPECTED_PREFIX_RELATIVE = ".venv-fp005"
DEFAULT_MANIFEST = "docs/fp005-publication-candidate.json"
EVIDENCE_FILENAME = "bootstrap-preflight-results.json"
EXTERNAL_DEPENDENCIES = {
    "alembic": "alembic",
    "sqlalchemy": "SQLAlchemy",
    "psycopg": "psycopg",
    "pytest": "pytest",
}
PACKAGE_PROBES = tuple(name for name, _ in fp005_bootstrap.INTERNAL_PACKAGES)
MODULE_PROBES = (
    "fp005_development_lab",
    "fp005_capacity_support",
    "fp005_owner_validation",
    "fp005_retained_migration",
    "fp005_migration_adapter",
    "fp004_migration_adapter",
    "fp005_final_profile",
    "fp004_final_profile",
    "fp005_migration_diagnostics",
    "fp005_capability_fixture",
)
PRIMARY_ENTRY_POINTS = (
    "scripts/fp005_h04_owner_validation.ps1",
    "scripts/fp005_retained_migration.py",
    "scripts/fp005_owner_validation.py",
    "scripts/fp005_final_lab.py",
    "scripts/fp004_final_lab.py",
    "scripts/fp005_capacity_validation.py",
    "scripts/fp005_final_capacity.py",
    "scripts/fp005_final_profile_plugin.py",
    "scripts/fp005_development_lab.py",
    "scripts/fp005_capacity_support.py",
)
SUPPORTING_ENTRY_POINTS = (
    "scripts/fp005_h04_evidence.py",
    "scripts/fp005_migration_adapter.py",
    "scripts/fp004_migration_adapter.py",
    "tests/final_lab/test_fp005_capacity.py",
    "tests/final_lab/test_fp005_historical_capacity.py",
    "tests/final_lab/test_fp005_post_capacity.py",
)
DYNAMIC_CAPABILITY_RELATIVE = "tests/eng_lab/test_fp005_lab_capability.py"


class PreflightError(RuntimeError):
    def __init__(
        self, classification: str, reason: str, *, module: str | None = None,
        exit_code: int = 2,
    ) -> None:
        super().__init__(reason)
        self.classification = classification
        self.reason = reason
        self.module = module
        self.exit_code = exit_code


def _default_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home()
    return root / "Temp/opencode/fp005-h04-evidence"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _relative(path: Path, root: Path) -> str:
    try:
        resolved = path.resolve()
    except OSError:
        return path.name
    if resolved.is_relative_to(root):
        return resolved.relative_to(root).as_posix()
    return path.name


def _version(distribution: str | None) -> str | None:
    if not distribution:
        return None
    try:
        import importlib.metadata

        return importlib.metadata.version(distribution)
    except Exception:
        return None


def _is_internal_module(name: str | None) -> bool:
    if not name:
        return False
    top_level = name.split(".", 1)[0]
    return top_level in fp005_bootstrap.CONTROLLED_TOP_LEVEL or top_level.startswith(
        ("eaag_", "fp004_", "fp005_"),
    )


def _record_failure(record, *, classification, reason, module, exit_code):
    record["status"] = "H04_BOOTSTRAP_PREFLIGHT_FAILED"
    record["classification"] = classification
    record["reasonCode"] = reason
    record["failedModule"] = module
    record["exitCode"] = exit_code
    record["checks"]["bootstrapReady"] = False


def _check_interpreter(record, root: Path, expected_interpreter: Path) -> None:
    expected = Path(expected_interpreter)
    actual = Path(sys.executable)
    prefix = Path(sys.prefix)
    expected_prefix = root / EXPECTED_PREFIX_RELATIVE
    command = fp005_bootstrap.python_command("-c", "pass")
    subprocess_matches = (
        Path(command[0]).resolve() == actual.resolve()
        and command[1:] == ["-B", "-c", "pass"]
    )
    matches = (
        expected.is_file()
        and actual.resolve() == expected.resolve()
        and prefix.resolve() == expected_prefix.resolve()
        and sys.version_info[:2] == (3, 12)
        and subprocess_matches
    )
    record["expectedInterpreter"] = _relative(expected, root)
    record["interpreter"] = {
        "relativePath": _relative(actual, root),
        "prefixRelative": _relative(prefix, root),
        "version": (
            f"{sys.version_info.major}.{sys.version_info.minor}."
            f"{sys.version_info.micro}"
        ),
        "subprocessExecutableRelative": _relative(Path(command[0]), root),
        "subprocessConsistent": subprocess_matches,
        "matchesExpected": matches,
    }
    record["checks"]["interpreterPinned"] = matches
    if not matches:
        raise PreflightError(
            "INTERPRETER_MISMATCH", "PINNED_FP005_INTERPRETER_REQUIRED",
            module="python", exit_code=4,
        )


def _check_external_dependencies(record) -> None:
    dependencies = {}
    missing = []
    for module_name, distribution in EXTERNAL_DEPENDENCIES.items():
        try:
            spec = importlib.util.find_spec(module_name)
        except (ImportError, ValueError):
            spec = None
        if spec is None:
            dependencies[module_name] = {"present": False, "version": None}
            missing.append(module_name)
        else:
            dependencies[module_name] = {
                "present": True,
                "version": _version(distribution),
            }
    record["externalDependencies"] = dependencies
    record["missingExternalDependencies"] = missing
    record["checks"]["externalDependenciesPresent"] = not missing
    if missing:
        raise PreflightError(
            "EXTERNAL_DEPENDENCY_MISSING", "EXTERNAL_DEPENDENCY_NOT_INSTALLED",
            module=missing[0], exit_code=3,
        )


def _import_probe(name: str):
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as error:
        missing = error.name
        if _is_internal_module(missing):
            raise PreflightError(
                "INTERNAL_PACKAGE_RESOLUTION_FAILURE",
                "INTERNAL_MODULE_IMPORT_FAILED", module=missing, exit_code=2,
            ) from None
        raise PreflightError(
            "EXTERNAL_DEPENDENCY_MISSING", "EXTERNAL_DEPENDENCY_NOT_INSTALLED",
            module=missing, exit_code=3,
        ) from None


def _check_internal_origins(record, root: Path) -> None:
    package_origins = {}
    for name in PACKAGE_PROBES:
        record["currentModule"] = name
        module = _import_probe(name)
        file_value = getattr(module, "__file__", None)
        if not isinstance(file_value, str):
            raise PreflightError(
                "INTERNAL_PACKAGE_RESOLUTION_FAILURE",
                "PACKAGE_ORIGIN_MISSING", module=name, exit_code=2,
            )
        package_origins[name] = _relative(Path(file_value), root)
    record["requiredPackageOrigins"] = package_origins
    module_origins = {}
    for name in MODULE_PROBES:
        record["currentModule"] = name
        module = _import_probe(name)
        file_value = getattr(module, "__file__", None)
        if not isinstance(file_value, str):
            raise PreflightError(
                "INTERNAL_PACKAGE_RESOLUTION_FAILURE",
                "MODULE_ORIGIN_MISSING", module=name, exit_code=2,
            )
        module_origins[name] = _relative(Path(file_value), root)
    record["validationModuleOrigins"] = module_origins
    try:
        loaded = fp005_bootstrap.verify_origins(root)
    except fp005_bootstrap.BootstrapError as error:
        raise PreflightError(
            "INTERNAL_PACKAGE_RESOLUTION_FAILURE", error.reason,
            module=error.module, exit_code=2,
        ) from None
    record["loadedInternalModuleOrigins"] = loaded
    record["currentModule"] = None


def _check_dynamic_capability(record, root: Path) -> None:
    record["currentModule"] = "capacity_capability_module"
    support = _import_probe("fp005_capacity_support")
    try:
        module = support.capability_module()
    except fp005_bootstrap.BootstrapError as error:
        raise PreflightError(
            "INTERNAL_PACKAGE_RESOLUTION_FAILURE", error.reason,
            module=error.module, exit_code=2,
        ) from None
    file_value = getattr(module, "__file__", None)
    relative = _relative(Path(file_value), root) if isinstance(file_value, str) else None
    authorized = relative == DYNAMIC_CAPABILITY_RELATIVE
    record["dynamicCapability"] = {
        "path": DYNAMIC_CAPABILITY_RELATIVE,
        "loaded": True,
        "originAuthorized": authorized,
        "capabilityCasePresent": hasattr(module, "CapabilityCase"),
    }
    record["checks"]["dynamicCapabilityLoad"] = authorized and hasattr(
        module, "CapabilityCase",
    )
    if not record["checks"]["dynamicCapabilityLoad"]:
        raise PreflightError(
            "INTERNAL_PACKAGE_RESOLUTION_FAILURE",
            "DYNAMIC_CAPABILITY_ORIGIN_REJECTED",
            module="capacity_capability_module", exit_code=2,
        )
    try:
        fp005_bootstrap.verify_origins(root)
    except fp005_bootstrap.BootstrapError as error:
        raise PreflightError(
            "INTERNAL_PACKAGE_RESOLUTION_FAILURE", error.reason,
            module=error.module, exit_code=2,
        ) from None
    record["currentModule"] = None


def _check_entry_points(record, root: Path) -> None:
    entry_points = {}
    for relative in PRIMARY_ENTRY_POINTS + SUPPORTING_ENTRY_POINTS:
        path = root / relative
        present = path.is_file()
        item = {"present": present, "kind": path.suffix.lstrip("."), "ready": False}
        if present:
            source = path.read_text(encoding="utf-8")
            if path.suffix == ".py":
                try:
                    compile(source, str(path), "exec")
                    item["syntaxValid"] = True
                except SyntaxError:
                    item["syntaxValid"] = False
                item["bootstrapReferenced"] = "fp005_bootstrap" in source
                item["ready"] = bool(item["syntaxValid"])
            elif path.suffix == ".ps1":
                item["bootstrapReferenced"] = (
                    "fp005_h04_bootstrap_preflight.py" in source
                    and "Invoke-BootstrapPreflight" in source
                )
                item["pinnedInterpreterReferenced"] = (
                    ".venv-fp005\\Scripts\\python.exe" in source
                    or ".venv-fp005/Scripts/python.exe" in source
                )
                item["candidateCheckReferenced"] = "Assert-Candidate" in source
                item["ready"] = bool(
                    item["bootstrapReferenced"] and item["pinnedInterpreterReferenced"]
                    and item["candidateCheckReferenced"]
                )
        entry_points[relative] = item
        if relative in PRIMARY_ENTRY_POINTS and not present:
            raise PreflightError(
                "BOOTSTRAP_ENTRY_POINT_FAILURE", "REQUIRED_ENTRY_POINT_MISSING",
                module=relative, exit_code=2,
            )
        if relative in PRIMARY_ENTRY_POINTS and path.suffix == ".py" and (
            not item.get("syntaxValid") or not item.get("bootstrapReferenced")
        ):
            raise PreflightError(
                "BOOTSTRAP_ENTRY_POINT_FAILURE",
                "ENTRY_POINT_BOOTSTRAP_OR_SYNTAX_INVALID",
                module=relative, exit_code=2,
            )
        if relative == "scripts/fp005_h04_owner_validation.ps1" and not item["ready"]:
            raise PreflightError(
                "BOOTSTRAP_ENTRY_POINT_FAILURE",
                "ORCHESTRATOR_HARDENING_INVALID",
                module=relative, exit_code=2,
            )
        if relative in SUPPORTING_ENTRY_POINTS and not present:
            raise PreflightError(
                "BOOTSTRAP_ENTRY_POINT_FAILURE", "SUPPORTING_ENTRY_POINT_MISSING",
                module=relative, exit_code=2,
            )
        if relative in SUPPORTING_ENTRY_POINTS and path.suffix == ".py" and not (
            item.get("syntaxValid")
        ):
            raise PreflightError(
                "BOOTSTRAP_ENTRY_POINT_FAILURE", "SUPPORTING_ENTRY_POINT_SYNTAX_INVALID",
                module=relative, exit_code=2,
            )
    record["entryPoints"] = entry_points
    record["checks"]["entryPointsReady"] = all(
        item["ready"] for key, item in entry_points.items()
        if key in PRIMARY_ENTRY_POINTS
    ) and all(item["present"] for key, item in entry_points.items()
              if key in SUPPORTING_ENTRY_POINTS)


def _prepare_record(
    *, candidate_manifest: Path, expected_interpreter: Path, root: Path,
) -> dict[str, object]:
    manifest = Path(candidate_manifest)
    if not manifest.is_file():
        raise PreflightError(
            "BOOTSTRAP_PREFLIGHT_FAILURE", "CANDIDATE_MANIFEST_MISSING",
            module=DEFAULT_MANIFEST, exit_code=1,
        )
    candidate_sha = _sha(manifest)
    return {
        "stage": "FP005-S06-H04-R01_BOOTSTRAP_PREFLIGHT",
        "status": "H04_BOOTSTRAP_PREFLIGHT_PENDING",
        "classification": None,
        "reasonCode": None,
        "failedModule": None,
        "candidateManifest": _relative(manifest, root),
        "candidateSha256": candidate_sha,
        "currentCandidateSha256": candidate_sha,
        "repositoryRoot": ".",
        "expectedInterpreter": _relative(Path(expected_interpreter), root),
        "authorizedSourceRoots": [],
        "requiredPackageOrigins": {},
        "validationModuleOrigins": {},
        "loadedInternalModuleOrigins": {},
        "externalDependencies": {},
        "missingExternalDependencies": [],
        "entryPoints": {},
        "dynamicCapability": {},
        "checks": {
            "interpreterPinned": False,
            "repositoryRootResolved": False,
            "authorizedRootsPresent": False,
            "noShadowSources": False,
            "externalDependenciesPresent": False,
            "internalOriginsAuthorized": False,
            "entryPointsReady": False,
            "dynamicCapabilityLoad": False,
            "bootstrapReady": False,
        },
        "operationalExecutionPerformed": False,
        "databaseDockerMigrationAccess": False,
        "productionAllowed": False,
        "formalAcceptanceIssued": False,
        "exitCode": None,
        "steps": dict.fromkeys(STEPS, "NOT_EXECUTED"),
        "failedStep": None,
        "currentStep": None,
        "diagnostic": None,
    }


def run_preflight(
    *, candidate_manifest: Path | str | None = None,
    expected_interpreter: Path | str | None = None,
    root: Path = ROOT,
) -> tuple[dict[str, object], int]:
    root = Path(root).resolve(strict=True)
    manifest = Path(candidate_manifest) if candidate_manifest is not None else (
        root / DEFAULT_MANIFEST
    )
    expected = Path(expected_interpreter) if expected_interpreter is not None else (
        root / EXPECTED_INTERPRETER_RELATIVE
    )
    record = _prepare_record(
        candidate_manifest=manifest, expected_interpreter=expected, root=root,
    )
    try:
        run_step(record, "interpreter_validation",
                 lambda: _check_interpreter(record, root, expected))
        resolved_root = run_step(
            record, "repository_root_resolution",
            lambda: fp005_bootstrap.resolve_repository_root(root),
        )
        record["checks"]["repositoryRootResolved"] = True
        roots = run_step(
            record, "authorized_source_root_discovery",
            lambda: fp005_bootstrap.discover_source_roots(resolved_root),
        )
        record["authorizedSourceRoots"] = [
            path.relative_to(resolved_root).as_posix()
            if path != resolved_root else "." for path in roots
        ]
        record["checks"]["authorizedRootsPresent"] = True
        run_step(record, "required_layout_validation",
                 lambda: fp005_bootstrap.validate_layout(resolved_root))
        run_step(record, "shadow_source_detection",
                 lambda: fp005_bootstrap.reject_shadow_sources(resolved_root))
        record["checks"]["noShadowSources"] = True
        # Dependencies are checked before importing modules that require them.
        run_step(record, "external_dependency_validation",
                 lambda: _check_external_dependencies(record))

        def resolve_internal():
            fp005_bootstrap.bootstrap(resolved_root)  # Returns a report, never a Path.
            _check_internal_origins(record, resolved_root)

        run_step(record, "internal_package_resolution", resolve_internal)
        run_step(record, "internal_origin_verification",
                 lambda: fp005_bootstrap.verify_origins(resolved_root))
        record["checks"]["internalOriginsAuthorized"] = True
        run_step(record, "entry_point_readiness",
                 lambda: _check_entry_points(record, resolved_root))
        run_step(record, "dynamic_capability_loading",
                 lambda: _check_dynamic_capability(record, resolved_root))
        checks_ready = all(
            value for key, value in record["checks"].items()
            if key != "bootstrapReady"
        )
        record["checks"]["bootstrapReady"] = checks_ready
        if not checks_ready:
            raise PreflightError(
                "BOOTSTRAP_PREFLIGHT_FAILURE", "ONE_OR_MORE_CHECKS_FAILED",
                exit_code=2,
            )
        record["status"] = "H04_BOOTSTRAP_PREFLIGHT_PASS"
        record["classification"] = "BOOTSTRAP_READY"
        record["reasonCode"] = None
        record["failedModule"] = None
        record["exitCode"] = 0
        return record, 0
    except PreflightError as error:
        _record_failure(
            record, classification=error.classification, reason=error.reason,
            module=error.module, exit_code=error.exit_code,
        )
        record["diagnostic"] = exception_diagnostic(
            error, step=record["failedStep"], candidate_sha256=record["candidateSha256"],
            exit_code=error.exit_code,
        )
        return record, error.exit_code
    except fp005_bootstrap.BootstrapError as error:
        _record_failure(
            record, classification="INTERNAL_PACKAGE_RESOLUTION_FAILURE",
            reason=error.reason, module=error.module, exit_code=2,
        )
        record["diagnostic"] = exception_diagnostic(
            error, step=record["failedStep"], candidate_sha256=record["candidateSha256"],
            exit_code=2,
        )
        return record, 2
    except ModuleNotFoundError as error:
        missing = error.name
        record["diagnostic"] = exception_diagnostic(
            error, step=record["failedStep"], candidate_sha256=record["candidateSha256"],
            exit_code=2 if _is_internal_module(missing) else 3,
        )
        if _is_internal_module(missing):
            _record_failure(
                record, classification="INTERNAL_PACKAGE_RESOLUTION_FAILURE",
                reason="INTERNAL_MODULE_IMPORT_FAILED", module=missing, exit_code=2,
            )
            return record, 2
        _record_failure(
            record, classification="EXTERNAL_DEPENDENCY_MISSING",
            reason="EXTERNAL_DEPENDENCY_NOT_INSTALLED", module=missing, exit_code=3,
        )
        return record, 3
    except Exception as error:
        _record_failure(
            record, classification="BOOTSTRAP_PREFLIGHT_FAILURE",
            reason=type(error).__name__, module=record.get("currentModule"), exit_code=1,
        )
        record["diagnostic"] = exception_diagnostic(
            error, step=record["failedStep"], candidate_sha256=record["candidateSha256"],
            exit_code=1,
        )
        record["diagnostic"]["failedModule"] = record.get("currentModule")
        return record, 1


def _archive_write(output_dir: Path, payload: dict[str, object]) -> Path:
    directory = Path(output_dir)
    if directory.resolve().is_relative_to(ROOT):
        raise PreflightError(
            "BOOTSTRAP_PREFLIGHT_FAILURE", "REPOSITORY_EVIDENCE_OUTPUT_REJECTED",
        )
    for component in (directory, *directory.parents):
        if fp005_bootstrap._is_link(component):
            raise PreflightError(
                "BOOTSTRAP_PREFLIGHT_FAILURE", "LINKED_EVIDENCE_OUTPUT_REJECTED",
            )
    if fp005_bootstrap._is_link(directory / EVIDENCE_FILENAME):
        raise PreflightError(
            "BOOTSTRAP_PREFLIGHT_FAILURE", "LINKED_EVIDENCE_OUTPUT_REJECTED",
        )
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / EVIDENCE_FILENAME
    if path.exists():
        path.rename(directory / f"{path.stem}-{uuid4().hex}.json")
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return path


def publish_evidence(record, code, output_dir):
    """Reporting failures cannot overwrite an earlier bootstrap exception or exit."""
    original_diagnostic = record.get("diagnostic")
    try:
        record["currentStep"] = "evidence_serialization"
        record["steps"]["evidence_serialization"] = "PASS"
        # Serialize before any filesystem mutation; then archive only external evidence.
        json.dumps(record, ensure_ascii=True)
        result = dict(record, evidence=str(Path(output_dir) / EVIDENCE_FILENAME))
        output = json.dumps(result, separators=(",", ":"))
        _archive_write(Path(output_dir), record)
        return output, code
    except Exception as error:
        record["steps"]["evidence_serialization"] = "FAIL"
        record["checks"]["bootstrapReady"] = False
        reporting = exception_diagnostic(
            error, step="evidence_serialization",
            candidate_sha256=record.get("candidateSha256"), exit_code=code or 1,
        )
        if not code:
            code = 1
            record["failedStep"] = "evidence_serialization"
            record["status"] = "H04_BOOTSTRAP_PREFLIGHT_FAILED"
            record["classification"] = "BOOTSTRAP_PREFLIGHT_FAILURE"
            record["exitCode"] = code
        record["diagnostic"] = original_diagnostic or reporting
        record["reportingDiagnostic"] = reporting
        # Independent encoder avoids a failing json.dumps hook; no raw exception strings.
        try:
            return json.JSONEncoder(ensure_ascii=True).encode(record), code
        except Exception:
            # Last-resort constant JSON cannot expose secrets or mask the native failure.
            original_class = (original_diagnostic or reporting).get("exceptionClass", "")
            if not isinstance(original_class, str) or not re.fullmatch(
                r"[A-Za-z_][A-Za-z0-9_]{0,80}", original_class,
            ):
                original_class = "Unavailable"
            step = record.get("failedStep")
            step = step if step in STEPS else "candidate_evidence_initialization"
            candidate = record.get("candidateSha256")
            candidate = candidate if isinstance(candidate, str) and re.fullmatch(
                r"[0-9a-f]{64}", candidate,
            ) else ""
            return (
                '{"status":"H04_BOOTSTRAP_PREFLIGHT_FAILED",'
                '"classification":"DIAGNOSTIC_SERIALIZATION_FAILURE",'
                '"originalExceptionClass":"' + original_class + '",'
                '"failedStep":"' + step + '","candidateSha256":"' + candidate + '",'
                '"originalFailurePreservedInMemory":true,"exitCode":'
                + str(code or 1) + "}"
            ), code or 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-manifest", default=str(ROOT / DEFAULT_MANIFEST))
    parser.add_argument("--expected-interpreter",
                        default=str(ROOT / EXPECTED_INTERPRETER_RELATIVE))
    parser.add_argument("--output-dir", default=str(_default_dir()))
    args = parser.parse_args(argv)
    try:
        record, code = run_preflight(
            candidate_manifest=args.candidate_manifest,
            expected_interpreter=args.expected_interpreter,
        )
    except Exception as error:
        record = {
            "stage": "FP005-S06-H04-R01_BOOTSTRAP_PREFLIGHT",
            "status": "H04_BOOTSTRAP_PREFLIGHT_FAILED",
            "classification": "BOOTSTRAP_PREFLIGHT_FAILURE",
            "reasonCode": type(error).__name__,
            "failedModule": None,
            "exitCode": 1,
            "operationalExecutionPerformed": False,
            "databaseDockerMigrationAccess": False,
            "productionAllowed": False,
            "formalAcceptanceIssued": False,
            "checks": {"bootstrapReady": False},
            "candidateSha256": None,
            "steps": {
                **dict.fromkeys(STEPS, "NOT_EXECUTED"),
                "candidate_evidence_initialization": "FAIL",
            },
            "failedStep": "candidate_evidence_initialization",
            "diagnostic": exception_diagnostic(
                error, step="candidate_evidence_initialization",
                candidate_sha256=None, exit_code=1,
            ),
        }
        code = 1
    output, code = publish_evidence(record, code, args.output_dir)
    print(output)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
