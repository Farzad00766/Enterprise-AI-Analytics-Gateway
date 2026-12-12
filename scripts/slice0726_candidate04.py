"""Immutable Candidate04 test/evidence fixture, not a current-source validation bypass."""

import hashlib
import importlib
import sys
import zipfile
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "docs/slice-07-2-6-source-review-candidate04.zip"
ARCHIVE_SHA = "04185ff5ce90136da7bd7a5217790be2978381b8af72483f4fe268faec152a20"
REVIEW = "docs/slice-07-2-6-review-v726-review02.json"
REVIEW_SHA = "b5b37e6e93f33cf96f938cce9e8f715e0c7d25253a9cf188befd0d19d6256c79"


def historical_bindings():
    from audit_lease_evidence import decode_json

    hashes = {
        ARCHIVE.relative_to(ROOT).as_posix(): ARCHIVE_SHA,
        REVIEW: REVIEW_SHA,
        "docs/slice-07-2-6-target-diagnostic-owner01.json": (
            "a36664b41beb457dec39c2400ad02a2f9a6db4608bb91f866cbe0648266f647c"
        ),
        "docs/slice-07-2-6-function-catalog-offline-proof.json": (
            "9556bbe056d07ad39e7200e82bdc731b5014723463ce6a541f9ff19632d021ae"
        ),
        "docs/13-development/slice-07-2-6-function-catalog-investigation.md": (
            "a935bcb1c88c5c2671fb807275a587b66767c4d2c91416b9ee6c78b00c873105"
        ),
        "tests/secrets/test_slice0726_function_catalog_proof.py": (
            "abb60d26ecaf5b10da237eea6a38c3bca7a2b4525b9c6966e6c9d35c432121d3"
        ),
    }
    for name, fingerprint in hashes.items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != fingerprint:
            raise ValueError("candidate04-history-drift")
    review = decode_json((ROOT / REVIEW).read_bytes())
    if review["passed"] is not True:
        raise ValueError("candidate04-review-not-passed")
    return hashes


@contextmanager
def historical_tests(scratch):
    """Run two immutable historical attestation tests against their actual frozen bytes."""
    historical_bindings()
    temporary = TemporaryDirectory(
        prefix="s0726-candidate04-", dir=r"C:\Users\user\AppData\Local\Temp\opencode"
    )
    destination = Path(temporary.name)
    with zipfile.ZipFile(ARCHIVE) as archive:
        for name in archive.namelist():
            path = destination / name
            if not path.resolve().is_relative_to(destination.resolve()):
                raise ValueError("unsafe-historical-archive-path")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(archive.read(name))
    for name in ("docs/slice-07-2-6-target-diagnostic-owner01.json", REVIEW):
        (destination / name).write_bytes((ROOT / name).read_bytes())
    sys.path.insert(0, str(ROOT / "tests/secrets"))
    try:
        with ExitStack() as stack:
            for name in ("diagnose_slice0726_target", "test_slice0726_function_catalog_proof"):
                stack.enter_context(
                    patch.object(importlib.import_module(name), "ROOT", destination)
                )
            yield
    finally:
        sys.path.pop(0)
        temporary.cleanup()
