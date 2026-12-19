"""Deterministic ACC-01 application-image runtime-input fingerprint.

Covers only files copied or consumed by the application/console Docker build
stages. Probe scripts, tests, documentation, evidence and candidate manifests
are intentionally excluded so probe-only changes never trigger app rebuilds.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path

SCHEMA_VERSION = "acc01-runtime-inputs-v1"
RUNTIME_FILES = (
    ".dockerignore",
    "package.json",
    "package-lock.json",
    "apps/web-console/package.json",
    "apps/web-console/index.html",
    "apps/web-console/tsconfig.json",
    "apps/web-console/vite.config.ts",
    "packages/shared-ui/package.json",
    "deployments/local/acc01/Dockerfile",
    "tooling/requirements-acc01-linux.lock",
)
RUNTIME_DIRS = (
    "apps/control-plane/src",
    "apps/web-console/src",
    "apps/web-console/dev",
    "apps/web-console/public",
    "packages/domain/src",
    "packages/application/src",
    "packages/persistence/src",
    "packages/identity-adapters/src",
    "packages/policy-engine/src",
    "packages/shared-ui/src",
)
EXCLUDED_PARTS = frozenset({
    "__pycache__", ".pytest_cache", "node_modules", "dist", "studio-dist",
})
EXCLUDED_SUFFIXES = (".pyc", ".pyo")


def _safe_file(root, relative):
    path = root / relative
    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
        raise RuntimeError("Required runtime input unavailable: " + relative)
    return path


def _collect_files(root):
    root = root.resolve()
    files = set()
    for relative in RUNTIME_FILES:
        _safe_file(root, relative)
        files.add(Path(relative))
    for directory in RUNTIME_DIRS:
        base = root / directory
        if base.is_symlink() or not base.is_dir() or not base.resolve().is_relative_to(root):
            raise RuntimeError("Required runtime input directory unavailable: " + directory)
        for current, dirs, names in os.walk(base, followlinks=False):
            current_path = Path(current)
            if any(part in EXCLUDED_PARTS for part in current_path.relative_to(root).parts):
                dirs[:] = []
                continue
            kept_dirs = []
            for name in sorted(dirs):
                if name in EXCLUDED_PARTS:
                    continue
                if (current_path / name).is_symlink():
                    raise RuntimeError("Runtime input symlink directory rejected")
                kept_dirs.append(name)
            dirs[:] = kept_dirs
            for name in sorted(names):
                path = current_path / name
                if path.is_symlink() or not path.is_file():
                    raise RuntimeError("Runtime input symlink or non-file rejected")
                if name.endswith(EXCLUDED_SUFFIXES):
                    continue
                files.add(path.relative_to(root))
    return tuple(sorted(files, key=lambda item: item.as_posix()))


def compute_fingerprint(root):
    root = Path(root).resolve()
    digest = hashlib.sha256()
    digest.update(SCHEMA_VERSION.encode("ascii") + b"\0")
    files = _collect_files(root)
    for relative in files:
        path = _safe_file(root, relative.as_posix())
        content_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        digest.update(relative.as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(content_hash.encode("ascii"))
        digest.update(b"\n")
    return {
        "schemaVersion": SCHEMA_VERSION,
        "fingerprint": digest.hexdigest(),
        "inputs": len(files),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = parser.parse_args()
    try:
        value = compute_fingerprint(Path(args.root))
    except (OSError, RuntimeError, ValueError):
        raise SystemExit("ACC-01 runtime fingerprint failed closed; no raw details emitted.") from None
    print(json.dumps(value, separators=(",", ":"), sort_keys=True))


if __name__ == "__main__":
    main()
