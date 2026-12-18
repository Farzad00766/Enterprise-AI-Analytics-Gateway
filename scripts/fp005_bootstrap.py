"""Centralized inert validation bootstrap for FP005-S06-H04 Owner tooling.

Repository location is derived from this module's file location, never from the
current working directory, an active virtual environment or inherited
PYTHONPATH. Importing this module performs no database, Docker, migration,
network or filesystem-mutating operation. Callers explicitly invoke
``bootstrap()`` before importing internal source packages.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROOT_MARKER = "pyproject.toml"

INTERNAL_PACKAGES = (
    ("eaag_domain", "packages/domain/src"),
    ("eaag_application", "packages/application/src"),
    ("eaag_persistence", "packages/persistence/src"),
    ("eaag_identity_adapters", "packages/identity-adapters/src"),
    ("eaag_policy_engine", "packages/policy-engine/src"),
    ("eaag_control_plane", "apps/control-plane/src"),
)

# Deterministic order matching the existing Owner harness contract.
SOURCE_ROOTS = (
    ".", "scripts", "apps/control-plane/src",
    "tests/context", "tests/policy", "tests/unit",
    "packages/application/src", "packages/domain/src",
    "packages/identity-adapters/src", "packages/persistence/src",
    "packages/policy-engine/src",
)

TOOLING_FILES = {
    "scripts": (
        "fp005_bootstrap.py",
        "fp005_bootstrap_diagnostics.py",
        "fp005_audit_evidence.py",
        "fp005_reconcile_audit_evidence.py",
        "fp005_capacity_support.py",
        "fp005_development_lab.py",
        "fp005_final_capacity.py",
        "fp005_final_lab.py",
        "fp005_final_profile.py",
        "fp005_final_profile_plugin.py",
        "fp004_final_lab.py",
        "fp004_final_profile.py",
        "fp004_migration_adapter.py",
        "fp005_h04_bootstrap_preflight.py",
        "fp005_h04_evidence.py",
        "fp005_migration_adapter.py",
        "fp005_migration_diagnostics.py",
        "fp005_owner_validation.py",
        "fp005_retained_migration.py",
        "fp005_capacity_validation.py",
        "fp005_capability_fixture.py",
    ),
    "tests/context": ("context_fixtures.py",),
    "tests/policy": ("policy_fixtures.py",),
    "tests/unit": ("slice_fixtures.py",),
}

CONTROLLED_TOP_LEVEL = {
    **{name: relative for name, relative in INTERNAL_PACKAGES},
    **{
        Path(filename).stem: relative
        for relative, filenames in TOOLING_FILES.items()
        for filename in filenames
    },
}


class BootstrapError(RuntimeError):
    """Fail-closed, sanitized bootstrap diagnosis without raw environment data."""

    classification = "INTERNAL_PACKAGE_RESOLUTION_FAILURE"

    def __init__(self, reason: str, *, module: str | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.module = module


def _is_link(path: Path) -> bool:
    return path.is_symlink() or bool(getattr(path, "is_junction", lambda: False)())


def _validate_root(root: Path) -> Path:
    candidate = Path(root)
    if not candidate.exists() or not candidate.is_dir():
        raise BootstrapError("BOOTSTRAP_ROOT_MISSING")
    resolved = candidate.resolve(strict=True)
    if not (resolved / ROOT_MARKER).is_file():
        raise BootstrapError("BOOTSTRAP_ROOT_MARKER_MISSING")
    return resolved


def resolve_repository_root(root: Path = ROOT) -> Path:
    """Return a validated Path, unlike bootstrap(), which returns a report."""
    return _validate_root(root)


def discover_source_roots(root: Path = ROOT) -> tuple[Path, ...]:
    """Discover required directories without importing packages or changing paths."""
    resolved = resolve_repository_root(root)
    return tuple(_validate_relative_directory(resolved, value) for value in SOURCE_ROOTS)


def reject_shadow_sources(root: Path = ROOT) -> None:
    """Public read-only shadow check shared by bootstrap and its preflight."""
    _reject_shadow_sources(resolve_repository_root(root))


def _validate_relative_directory(root: Path, relative: str) -> Path:
    relative_path = Path(relative)
    if relative == ".":
        return root
    if (
        relative_path.is_absolute() or relative_path.drive
        or ".." in relative_path.parts or not relative_path.parts
    ):
        raise BootstrapError("BOOTSTRAP_SOURCE_ROOT_REJECTED", module=relative)
    current = root
    for part in relative_path.parts:
        current = current / part
        if _is_link(current):
            raise BootstrapError("BOOTSTRAP_SOURCE_ROOT_LINK_REJECTED", module=relative)
    if not current.exists() or not current.is_dir():
        raise BootstrapError("BOOTSTRAP_REQUIRED_DIRECTORY_MISSING", module=relative)
    resolved = current.resolve(strict=True)
    if not resolved.is_relative_to(root) or resolved == root:
        raise BootstrapError("BOOTSTRAP_SOURCE_ROOT_OUTSIDE_REPOSITORY", module=relative)
    return resolved


def _validate_package_entry(root: Path, package: str, relative: str) -> Path:
    source_root = _validate_relative_directory(root, relative)
    package_dir = source_root / package
    if _is_link(package_dir) or not package_dir.is_dir():
        raise BootstrapError("BOOTSTRAP_REQUIRED_PACKAGE_MISSING", module=package)
    entry = package_dir / "__init__.py"
    if _is_link(entry) or not entry.is_file():
        raise BootstrapError("BOOTSTRAP_PACKAGE_ENTRY_MISSING", module=package)
    if not entry.resolve(strict=True).is_relative_to(source_root):
        raise BootstrapError("BOOTSTRAP_PACKAGE_ORIGIN_INVALID", module=package)
    return source_root


def _validate_tooling_files(root: Path, relative: str, filenames: tuple[str, ...]) -> Path:
    source_root = _validate_relative_directory(root, relative)
    for filename in filenames:
        path = source_root / filename
        if _is_link(path) or not path.is_file():
            raise BootstrapError("BOOTSTRAP_REQUIRED_FILE_MISSING", module=filename)
        if not path.resolve(strict=True).is_relative_to(source_root):
            raise BootstrapError("BOOTSTRAP_REQUIRED_FILE_OUTSIDE_ROOT", module=filename)
    return source_root


def validate_layout(root: Path = ROOT) -> Path:
    """Validate authorized source roots and required package/tooling entries."""
    resolved = _validate_root(root)
    for relative in SOURCE_ROOTS:
        _validate_relative_directory(resolved, relative)
    for package, relative in INTERNAL_PACKAGES:
        _validate_package_entry(resolved, package, relative)
    for relative, filenames in TOOLING_FILES.items():
        _validate_tooling_files(resolved, relative, filenames)
    return resolved


def authorized_paths(root: Path = ROOT) -> tuple[Path, ...]:
    """Return deterministic absolute authorized import roots after validation."""
    resolved = validate_layout(root)
    return tuple((resolved / relative).resolve(strict=True) for relative in SOURCE_ROOTS)


def authorized_path_string(root: Path = ROOT) -> str:
    return os.pathsep.join(str(path) for path in authorized_paths(root))


def _entry_resolved(entry: object) -> Path | None:
    if entry is None:
        return None
    text = str(entry)
    try:
        candidate = Path.cwd() if text == "" else Path(text)
        if not candidate.is_absolute():
            candidate = Path.cwd() / candidate
        resolved = candidate.resolve(strict=True)
    except (OSError, ValueError):
        return None
    return resolved


def _reject_shadow_sources(root: Path) -> None:
    authorized_paths(root)
    for entry in tuple(sys.path):
        resolved = _entry_resolved(entry)
        if resolved is None or not resolved.is_dir():
            continue
        for top_level in sorted(CONTROLLED_TOP_LEVEL):
            present = (resolved / top_level).exists() or (
                resolved / f"{top_level}.py"
            ).exists()
            expected = (root / CONTROLLED_TOP_LEVEL[top_level]).resolve(strict=True)
            if present and resolved != expected:
                raise BootstrapError(
                    "BOOTSTRAP_SHADOW_SOURCE_REJECTED", module=top_level,
                )


def verify_origins(root: Path = ROOT) -> dict[str, dict[str, str]]:
    """Verify every already-loaded internal module resolves from its authorized root."""
    resolved_root = _validate_root(root)
    origins: dict[str, dict[str, str]] = {}
    for name, module in tuple(sys.modules.items()):
        top_level = name.split(".", 1)[0]
        relative = CONTROLLED_TOP_LEVEL.get(top_level)
        if relative is None or module is None:
            continue
        expected_root = (resolved_root / relative).resolve(strict=True)
        if top_level in dict(INTERNAL_PACKAGES):
            expected_root = expected_root / top_level
        file_value = getattr(module, "__file__", None)
        if not isinstance(file_value, str):
            raise BootstrapError("BOOTSTRAP_MODULE_ORIGIN_INVALID", module=name)
        try:
            origin = Path(file_value).resolve(strict=True)
        except OSError:
            raise BootstrapError("BOOTSTRAP_MODULE_ORIGIN_INVALID", module=name) from None
        if not origin.is_relative_to(expected_root) or origin == expected_root:
            raise BootstrapError("BOOTSTRAP_MODULE_ORIGIN_REJECTED", module=name)
        paths = getattr(module, "__path__", None)
        if paths is not None:
            for package_path in tuple(paths):
                try:
                    resolved_path = Path(package_path).resolve(strict=True)
                except OSError:
                    raise BootstrapError(
                        "BOOTSTRAP_MODULE_ORIGIN_INVALID", module=name,
                    ) from None
                if not resolved_path.is_relative_to(expected_root):
                    raise BootstrapError(
                        "BOOTSTRAP_MODULE_ORIGIN_REJECTED", module=name,
                    )
        origins[name] = {
            "relativePath": origin.relative_to(resolved_root).as_posix(),
            "relativeRoot": relative,
        }
    return origins


def bootstrap(root: Path = ROOT) -> dict[str, object]:
    """Validate and normalize sys.path deterministically; safe to call repeatedly."""
    resolved_root = validate_layout(root)
    _reject_shadow_sources(resolved_root)
    verify_origins(resolved_root)
    desired = [str(path) for path in authorized_paths(resolved_root)]
    authorized_resolved = {str(path.resolve()) for path in authorized_paths(resolved_root)}
    remaining: list[str] = []
    for entry in sys.path:
        resolved = _entry_resolved(entry)
        if resolved is not None and str(resolved) in authorized_resolved:
            continue
        remaining.append(entry)
    normalized = desired + remaining
    if normalized != sys.path:
        sys.path[:] = normalized
    verify_origins(resolved_root)
    return {
        "status": "BOOTSTRAP_READY",
        "repositoryRoot": ".",
        "authorizedPaths": [
            path.relative_to(resolved_root).as_posix() if path != resolved_root else "."
            for path in authorized_paths(resolved_root)
        ],
        "interpreter": {
            "relativePath": _display_relative(Path(sys.executable), resolved_root),
            "version": (
                f"{sys.version_info.major}.{sys.version_info.minor}."
                f"{sys.version_info.micro}"
            ),
        },
        "modulesImported": False,
    }


def _display_relative(path: Path, root: Path) -> str:
    try:
        resolved = path.resolve()
    except OSError:
        return path.name
    if resolved.is_relative_to(root):
        return resolved.relative_to(root).as_posix()
    return path.name


def child_environment(
    *, base: dict[str, str] | None = None, extra: dict[str, str] | None = None,
    root: Path = ROOT,
) -> dict[str, str]:
    """Build a sanitized child environment with deterministic authorized paths."""
    resolved_root = validate_layout(root)
    environment = dict(os.environ if base is None else base)
    if extra:
        environment.update({str(key): str(value) for key, value in extra.items()})
    for name in (
        "PYTHONHOME", "PYTHONPATH", "PYTHONSTARTUP", "PYTHONINSPECT",
        "VIRTUAL_ENV", "VIRTUAL_ENV_PROMPT",
    ):
        environment.pop(name, None)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONNOUSERSITE"] = "1"
    environment["PYTHONPATH"] = authorized_path_string(resolved_root)
    return environment


def python_command(*arguments: object) -> list[str]:
    """Return a child command pinned to this interpreter without interpreter lookup."""
    return [sys.executable, "-B", *(str(argument) for argument in arguments)]


def load_module_from_path(
    module_name: str, relative_path: str, *, root: Path = ROOT,
) -> object:
    """Dynamically load an authorized repository source module and verify origins."""
    if not isinstance(module_name, str) or not module_name:
        raise BootstrapError("BOOTSTRAP_DYNAMIC_MODULE_NAME_REJECTED")
    resolved_root = validate_layout(root)
    bootstrap(resolved_root)
    if (module_name, relative_path) != (
        "capacity_capability_module", "tests/eng_lab/test_fp005_lab_capability.py",
    ):
        raise BootstrapError("BOOTSTRAP_DYNAMIC_PATH_REJECTED", module=module_name)
    relative = Path(relative_path)
    if (
        relative.is_absolute() or relative.drive or ".." in relative.parts or not relative.parts
    ):
        raise BootstrapError(
            "BOOTSTRAP_DYNAMIC_PATH_REJECTED", module=module_name,
        )
    current = resolved_root
    for part in relative.parts:
        current = current / part
        if _is_link(current):
            raise BootstrapError(
                "BOOTSTRAP_DYNAMIC_PATH_REJECTED", module=module_name,
            )
    if not current.is_file():
        raise BootstrapError(
            "BOOTSTRAP_DYNAMIC_MODULE_MISSING", module=module_name,
        )
    resolved = current.resolve(strict=True)
    if not resolved.is_relative_to(resolved_root):
        raise BootstrapError(
            "BOOTSTRAP_DYNAMIC_PATH_REJECTED", module=module_name,
        )
    spec = importlib.util.spec_from_file_location(module_name, resolved)
    if spec is None or spec.loader is None:
        raise BootstrapError(
            "BOOTSTRAP_DYNAMIC_MODULE_UNAVAILABLE", module=module_name,
        )
    module = importlib.util.module_from_spec(spec)
    previous = sys.modules.get(module_name)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        if previous is None:
            sys.modules.pop(module_name, None)
        else:
            sys.modules[module_name] = previous
    verify_origins(resolved_root)
    return module
