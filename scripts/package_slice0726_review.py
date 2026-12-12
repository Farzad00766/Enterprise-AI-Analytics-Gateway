"""Package only offline Slice 07.2.6 evidence; never read private configuration."""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

from audit_lease_evidence import decode_json
from run_slice0723_offline import ROOT, digest, verify_inputs
from run_slice0723_recovery import canonical_sha
from run_slice0726_recovery import FROZEN, approved_population, historical
from slice0726_candidate04 import historical_bindings

SLICE = "07-2-6"
MARKERS = (
    "docs/.slice0723-used-66e3944f2a66c498f47a57d10e6327aca73b72f2f265cdc427d54f40ba2ec6aa/attempt.json",
    "docs/.slice0723-used-a83fb6b539279376465a16059cbf5d31b08d3f2a0621841f9cad054992edbac4/attempt.json",
)


def build(tag, output, *, stage10=False):
    slice_name = "07-2-7" if stage10 else SLICE
    markers = set(MARKERS)
    if stage10:
        markers.update(
            p.relative_to(ROOT).as_posix()
            for p in (ROOT / "docs").glob(".slice0723-used-*/attempt.json")
            if p.is_file()
        )
    prechange, sources = verify_inputs()
    failed, _, retained = historical(prechange)
    approved_population()
    prior = decode_json((ROOT / "docs/slice-07-2-6-offline-candidate04.json").read_bytes())
    if stage10:
        from run_slice0727_recovery import historical as stage10_history

        failed, retained, _, _ = stage10_history()
        prior = decode_json(
            (ROOT / "docs/slice-07-2-6-offline-candidate05-final.json").read_bytes()
        )
    reports = {
        stage: decode_json((ROOT / f"docs/slice-{slice_name}-{stage}-{tag}.json").read_bytes())
        for stage in ("offline", "quality", "foundation")
    }
    for report in reports.values():
        if (
            report["passed"] is not True
            or report["exitCode"] != 0
            or report["sources"] != sources
            or report["postgresqlTestsExecuted"] is not False
        ):
            raise ValueError("unapproved-final-validation")
    offline = reports["offline"]
    if not set(prior["offlineIds"]).issubset(offline["offlineIds"]) or (
        offline["postgresqlIds"] != prior["postgresqlIds"]
    ):
        raise ValueError("historical-identifiers-lost")
    # Match the protected migration fingerprints, never merely inventory the current files.
    earlier = decode_json((ROOT / "docs/slice-07-2-2-prechange.json").read_bytes())
    migrations = earlier["appliedMigrationHashes"] | prechange["candidateMigrationHashes"]
    for name, sha in migrations.items():
        if digest(ROOT / name) != sha:
            raise ValueError("applied-migration-drift")
    evidence = {}
    for stage in reports:
        name = f"docs/slice-{slice_name}-{stage}-{tag}.json"
        evidence[name] = digest(ROOT / name)
        if stage != "quality":
            companion = name.removesuffix(".json") + "-companion.json"
            evidence[companion] = digest(ROOT / companion)
            if evidence[companion] != reports[stage]["companionSha256"]:
                raise ValueError("final-companion-drift")
    inventory = {
        "slice": "07.2.7" if stage10 else "07.2.6",
        "candidate": tag,
        "status": (
            "SLICE_07_2_7_CANDIDATE01_OFFLINE_COMPLETE_PENDING_INDEPENDENT_REVIEW"
            if stage10
            else "SLICE_07_2_6_CANDIDATE05_OFFLINE_IMPLEMENTED_PENDING_INDEPENDENT_REVIEW"
        ),
        "correctiveSourceSha256": canonical_sha(sources),
        "sources": sources,
        "candidate04History": historical_bindings(),
        "sourceDeltaFromCandidate05" if stage10 else "sourceDeltaFromCandidate04": {
            name: {
                "beforeSha256": prior["sources"].get(name),
                "afterSha256": fingerprint,
            }
            for name, fingerprint in sources.items()
            if prior["sources"].get(name) != fingerprint
        },
        "frozenEvidence": FROZEN,
        "consumptionMarkers": {name: digest(ROOT / name) for name in sorted(markers)},
        "preservation": {
            "protectedCount": prechange["protectedCount"],
            "priorAppliedCount": prechange["priorAppliedCount"],
            "migrationHashes": migrations,
            "priorTestIdentifiers": len(prior["offlineIds"]) + len(prior["postgresqlIds"]),
            "allPriorIdentifiersPreserved": True,
            "canonicalRetainedSha256": canonical_sha(retained),
        },
        "stage10Population" if stage10 else "stage09Population": {
            "originalIds": failed["postgresqlIds"] if stage10 else failed["testResult"]["ids"],
            "offline": 0 if stage10 else 129,
            "canonicalPostgresql": 212 if stage10 else 66,
            "isolatedPolicyPostgresql": 2,
            "additionalSelectedCases": [],
        },
        "validationEvidence": evidence,
        "offline": {
            k: offline[k]
            for k in ("testsRun", "passedCount", "failures", "errors", "skips", "newOfflineIds")
        },
        "postgresql": {"discovered": len(offline["postgresqlIds"]), "executed": False},
        "uniqueTestIdentifiers": len(offline["offlineIds"]) + len(offline["postgresqlIds"]),
        "candidateQuality": reports["quality"]["candidateChecks"],
        "inheritedQuality": {
            k: reports["quality"][k] for k in ("retainedHistoricalQualityPaths", "newByFileAndRule")
        },
        "operations": {
            "postgresqlAccessed": False,
            "fixtureExecuted": False,
            "containerExecuted": False,
            "migrationExecuted": False,
            "gitStaged": False,
            "gitPublished": False,
        },
        "disposition": {
            "P1-011": "Partial",
            "P1-012": "Partial",
            "VAL-013": "Open",
            "VAL-017": "Open",
            "INT-R03": "Unresolved",
            "stage10Authorized": False,
            "stage11Authorized": False,
            "GateA": "Blocked",
            "productionRuntime": "Disabled",
        },
    }
    if stage10:
        from run_slice0727_recovery import FAILED, FAILED_SHA

        inventory["stage10FrozenEvidence"] = {
            FAILED: FAILED_SHA,
            "docs/slice-07-2-6-accept-v726-accept05.json": (
                "bccf1daabf01c3363901147de74f3f79aa8374e10954e8007493281b50f6726a"
            ),
        }
        inventory["historicalAttribution"] = "unresolved; owner disposition not executed"
        inventory["repeatability"] = (
            "offline substitutes only; live proof required before acceptance"
        )
    inventory_path = ROOT / f"docs/slice-{slice_name}-validation-inventory-{tag}.json"
    manifest_path = ROOT / f"docs/slice-{slice_name}-source-review-manifest-{tag}.json"
    inventory_path.write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    # Explicit public source/documentation roots only; never traverse private target directories.
    paths = {ROOT / n for n in ("AGENTS.md", "CONTRIBUTING.md", "pyproject.toml")}
    for directory, suffixes in (
        ("scripts", {".py", ".ps1"}),
        ("packages", {".py", ".json", ".yaml", ".toml"}),
        ("tests", {".py"}),
        ("infrastructure/database", {".py", ".sql", ".yaml", ".ini", ".mako"}),
        ("schemas", {".json"}),
        ("examples", {".json"}),
        ("docs", {".md", ".json", ".zip"}),
    ):
        paths.update(
            p
            for p in (ROOT / directory).rglob("*")
            if p.is_file()
            and p.suffix in suffixes
            and not any(part.startswith(".") or part == "__pycache__" for part in p.parts)
        )
    paths.update(ROOT / name for name in markers)
    paths.discard(manifest_path)
    hashes = {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(paths)}
    manifest = {
        "slice": "07.2.7" if stage10 else "07.2.6",
        "candidate": tag,
        "correctiveSourceSha256": canonical_sha(sources),
        "sources": sources,
        "evidenceIncluded": evidence,
        "validationInventory": {
            "path": inventory_path.relative_to(ROOT).as_posix(),
            "sha256": digest(inventory_path),
        },
        "consumptionMarkers": inventory["consumptionMarkers"],
        "reviewPackageFileCount": len(hashes),
        "reviewPackageFiles": hashes,
        "selfExcludedFromHashList": True,
        "independentReviewRequired": True,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    with zipfile.ZipFile(output, "x", zipfile.ZIP_DEFLATED) as archive:
        for name in hashes:
            archive.write(ROOT / name, name)
        archive.write(manifest_path, manifest_path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist())) == len(hashes) + 1
        for name, sha in hashes.items():
            assert hashlib.sha256(archive.read(name)).hexdigest() == sha, name
        packaged = decode_json(archive.read(manifest_path.relative_to(ROOT).as_posix()))
        assert packaged == manifest
        for name, sha in packaged["evidenceIncluded"].items():
            assert hashlib.sha256(archive.read(name)).hexdigest() == sha
        for name, sha in sources.items():
            assert hashlib.sha256(archive.read(name)).hexdigest() == sha, name
    print(
        json.dumps(
            {
                "archive": str(output),
                "archiveSha256": digest(output),
                "entries": len(hashes) + 1,
                "correctiveSourceSha256": canonical_sha(sources),
                "inventorySha256": digest(inventory_path),
                "offlinePasses": offline["passedCount"],
                "postgresqlDiscovered": len(offline["postgresqlIds"]),
                "uniqueTestIdentifiers": inventory["uniqueTestIdentifiers"],
            },
            indent=2,
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stage10", action="store_true")
    args = parser.parse_args()
    from run_slice071_handoff import TAG

    if not TAG.fullmatch(args.tag):
        parser.error("canonical candidate tag required")
    build(args.tag, args.output, stage10=args.stage10)


if __name__ == "__main__":
    main()
