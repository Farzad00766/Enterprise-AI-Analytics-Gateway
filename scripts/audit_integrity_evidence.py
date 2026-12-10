"""Bind hardening to the actual uploaded Patch 2 evidence; no database or Git actions."""

import hashlib
from pathlib import Path
from typing import Any

from audit_lease_evidence import decode_json

PATCH2_HASHES = {
    "docs/slice-06-4-user-offline-off02.json": "fc135fa70bd5a9d904f74abb5b9f185fc50320f4b232561097aa670e2ef41ab2",
    "docs/slice-06-4-user-offline-off02-password-benchmark.json": "8e72b7b1d256a2f1ee6b141e96ec2d8c202ec9e59d13a5aee1c31eb7b352a0cf",
    "docs/slice-06-4-user-discovery-disc02.json": "87bebcb664d74a5e5e4575b97314d24bd3c9c71a755d07e490685aeb484915b9",
    "docs/slice-06-4-user-foundation-found02.json": "49121cbb75326e4cef4548b0616c546ed632a1afb47e4a982e66990081a66c71",
}
PATCH2_TAGS = {"offline": "off02", "discovery": "disc02", "foundation": "found02"}
COMMAND = "python scripts/validate_foundation.py --require-jsonschema --require-openapi"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def ids(value: Any) -> set[str]:
    if not isinstance(value, list) or not value or any(type(v) is not str for v in value):
        raise ValueError("invalid-integrity-test-identifiers")
    unique = set(value)
    if len(unique) != len(value) or any("_FailedTest" in v for v in unique):
        raise ValueError("invalid-integrity-test-identifiers")
    return unique


def clean_foundation(report: dict[str, Any]) -> None:
    if (report.get("foundationExitCode") != 0 or report["foundation"].get("passed") is not True
        or report["foundation"].get("errors") != [] or report["foundation"].get("warnings") != []
        or report["foundation"].get("command") != COMMAND):
        raise ValueError("integrity-foundation-not-clean")


def check_stage(report: dict[str, Any], stage: str, tag: str) -> None:
    if (report.get("stage") != stage or report.get("tag") != tag
        or report.get("passed") is not True or report.get("exitCode") != 0
        or report.get("postgresqlTestsExecuted") is not False):
        raise ValueError("invalid-integrity-offline-stage")
    if stage != "foundation" and (report.get("historicalIdentifiersPreserved") is not True
        or report.get("missingHistoricalIds") != []):
        raise ValueError("integrity-test-population-lost")


def load_patch2(root: Path) -> tuple[set[str], set[str], dict[str, str], dict[str, str]]:
    """Historical evidence may be reused for inventory, never as new execution."""
    records = {}
    for path, sha in PATCH2_HASHES.items():
        data = (root / path).read_bytes()
        if digest(data) != sha:
            raise ValueError("patch2-evidence-digest-mismatch")
        records[path] = decode_json(data)
    reports = {stage: records[f"docs/slice-06-4-user-{stage}-{tag}.json"]
               for stage, tag in PATCH2_TAGS.items()}
    for stage, tag in PATCH2_TAGS.items():
        check_stage(reports[stage], stage, tag)
    offline, discovery, foundation = (reports[s] for s in PATCH2_TAGS)
    off_ids, all_ids = ids(offline["discoveredTestIds"]), ids(discovery["discoveredTestIds"])
    source_map = offline["sources"]
    prior = offline["priorPartialEvidenceSha256"]
    if (len(off_ids) != 580 or len(all_ids) != 776 or not off_ids <= all_ids
        or offline.get("testsRun") != 580 or offline.get("testsPassed") != 580
        or discovery.get("testsRun") != 0
        or any(offline.get(k) != [] for k in ("failures", "errors", "skipped"))
        or len(source_map) != 207 or len(prior) != 4
        or any(r.get("sources") != source_map or r.get("priorPartialEvidenceSha256") != prior
               for r in reports.values())
        or offline.get("benchmarkSha256") != PATCH2_HASHES[
            "docs/slice-06-4-user-offline-off02-password-benchmark.json"]):
        raise ValueError("patch2-evidence-incomplete")
    clean_foundation(foundation)
    return off_ids, all_ids, source_map, prior


def require_reviewed_hardening(root: Path, sources: dict[str, str], prior: dict[str, str],
                               tags: dict[str, str]) -> dict[str, str]:
    old_off, old_all, _, patch1 = load_patch2(root)
    if prior != patch1:
        raise ValueError("patch1-evidence-differs-from-patch2-binding")
    # Bind to the code packaged for this hardening, not arbitrary future edits.
    binding = decode_json((root / "docs/slice-06-4-hardening-source-bindings.json").read_bytes())
    if binding.get("sources") != sources or binding.get("patch2EvidenceSha256") != PATCH2_HASHES:
        raise ValueError("hardening-source-binding-mismatch")
    artifacts = dict(PATCH2_HASHES)
    reports = {}
    for stage in ("offline", "discovery", "foundation"):
        tag = tags[stage]
        if tag in PATCH2_TAGS.values() or tag in {"off01", "disc01", "found01"}:
            raise ValueError("fresh-hardening-evidence-required")
        path = f"docs/slice-06-4-user-{stage}-{tag}.json"
        data = (root / path).read_bytes()
        r = decode_json(data)
        check_stage(r, stage, tag)
        if (r.get("sources") != sources or r.get("priorPartialEvidenceSha256") != prior
            or r.get("priorBarrierEvidenceSha256") != PATCH2_HASHES):
            raise ValueError("hardening-stage-source-or-evidence-mismatch")
        artifacts[path] = digest(data)
        reports[stage] = r
    off, disc, foundation = (reports[s] for s in ("offline", "discovery", "foundation"))
    o, a = ids(off["discoveredTestIds"]), ids(disc["discoveredTestIds"])
    if (not old_off <= o or not old_all <= a or not o <= a
        or o != ids(binding["testIdentifierSets"]["offline"])
        or a != ids(binding["testIdentifierSets"]["all"])
        or off.get("testsRun") != len(o) or off.get("testsPassed") != len(o)
        or disc.get("testsRun") != 0 or len(a - o) != 199
        or any(off.get(k) != [] for k in ("failures", "errors", "skipped"))):
        raise ValueError("hardening-regression-incomplete")
    benchmark = f"docs/slice-06-4-user-offline-{tags['offline']}-password-benchmark.json"
    benchmark_hash = digest((root / benchmark).read_bytes())
    if off.get("benchmarkSha256") != benchmark_hash:
        raise ValueError("hardening-benchmark-digest-mismatch")
    artifacts[benchmark] = benchmark_hash
    clean_foundation(foundation)
    artifacts.update(prior)
    return artifacts
