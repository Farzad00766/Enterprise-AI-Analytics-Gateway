"""Bounded H01 child bootstrap, only for source import-side-effect tests.

Not an installed-package independence test and never a runtime import facility.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGES = {
    "eaag_domain": "packages/domain/src",
    "eaag_application": "packages/application/src",
    "eaag_persistence": "packages/persistence/src",
    "eaag_identity_adapters": "packages/identity-adapters/src",
    "eaag_policy_engine": "packages/policy-engine/src",
    "eaag_control_plane": "apps/control-plane/src",
}


def bootstrap():
    assert sys.flags.isolated == 1, "Python isolated mode required"
    assert ROOT not in [Path(p).resolve() for p in sys.path if p]
    paths = []
    for package, relative in PACKAGES.items():
        path = (ROOT / relative).resolve(strict=True)
        assert path.is_relative_to(ROOT) and path != ROOT
        assert (path / package / "__init__.py").resolve(strict=True).is_relative_to(path)
        paths.append(str(path))
    sys.path[:0] = paths
    verify_origins()


def verify_origins():
    for name, module in tuple(sys.modules.items()):
        package = name.split(".")[0]
        if package not in PACKAGES:
            continue
        expected = (ROOT / PACKAGES[package] / package).resolve(strict=True)
        origin = getattr(module, "__file__", None)
        assert origin is not None, "Workspace namespace origin missing"
        assert Path(origin).resolve(strict=True).is_relative_to(expected), name
        for path in getattr(module, "__path__", ()):
            assert Path(path).resolve(strict=True).is_relative_to(expected), name
