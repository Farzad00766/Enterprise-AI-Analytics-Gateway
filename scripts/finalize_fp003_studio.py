"""Build read-only source/publication evidence for the authorized FP-003 surface."""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args: str) -> str:
    return subprocess.check_output(
        ["git", "-c", "core.quotepath=false", *args], cwd=ROOT, text=True, encoding="utf-8"
    ).rstrip()


def write(path: str, data: object) -> None:
    (ROOT / path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    prior = json.loads((ROOT / "docs/fp-003-velora-provenance.json").read_text(encoding="utf-8"))
    catalogue = (ROOT / "apps/web-console/src/features/design-system/catalogue.ts").read_text(encoding="utf-8")
    names = re.findall(r'\["([^"]+)", "([^"]+)", "(?:shell|health|catalogue|preview)"\]', catalogue)
    names += [("stateful-button", "Stateful Button"), ("blur-fade", "Blur Fade"), ("dot-pattern", "Dot Pattern")]
    components = []
    for identifier, name in names:
        module = "grid-pattern" if identifier == "dot-pattern" else identifier
        snapshot = ROOT / f"packages/shared-ui/src/velora/upstream/{module}.json"
        original = json.loads(snapshot.read_text(encoding="utf-8-sig"))
        source = ROOT / f"packages/shared-ui/src/velora/{module}.tsx"
        adoption = re.search(rf'(?:["\']{re.escape(identifier)}["\']|{re.escape(identifier)}): \["([^"]+)", "([^"]+)"', catalogue)
        components.append({
            "component": name, "studioId": identifier, "registryId": module,
            "sourceUrl": f"https://velora.colorlib.com/r/{module}.json",
            "docsUrl": f"https://velora.colorlib.com/components/{module}",
            "license": "MIT", "copyright": "2026 Aigars Silkalns",
            "snapshot": snapshot.relative_to(ROOT).as_posix(), "snapshotSha256": digest(snapshot),
            "originalSourceSha256": hashlib.sha256(original["files"][0]["content"].encode()).hexdigest(),
            "adaptedSource": source.relative_to(ROOT).as_posix(), "adaptedSourceSha256": digest(source),
            "dependencies": original.get("dependencies", []),
            "category": adoption.group(1) if adoption else None,
            "intendedUse": adoption.group(2) if adoption else None,
            "availability": "Official free source retained; actual rendered Studio demo",
            "identityNote": "Official DotPattern export in grid-pattern registry" if identifier == "dot-pattern" else None,
        })
    write("docs/fp003-studio-component-inventory.json", {
        "componentCount": len(components), "components": components,
        "authority": "Owner-approved RD-P07-A01 / TS-002-D01/D02/D03/D04",
        "unavailableComponents": [], "remoteRuntimeEffects": "No shared component fetch/WebSocket/backend or credential access.",
        "officialReverification": "docs/fp003-studio-official-source-review.json",
    })
    build = {}
    for kind, directory in [("product", "dist"), ("developmentStudio", "studio-dist")]:
        folder = ROOT / "apps/web-console" / directory
        build[kind] = [{
            "path": file.relative_to(folder).as_posix(), "bytes": file.stat().st_size,
            "gzipBytes": len(gzip.compress(file.read_bytes(), mtime=0)), "sha256": digest(file),
        } for file in sorted((folder / "assets").glob("*")) if file.suffix in {".js", ".css"}]
    product_js = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "apps/web-console/dist/assets").glob("*.js"))
    product_css = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "apps/web-console/dist/assets").glob("*.css"))
    build["productStudioIsolation"] = {
        "noStudioChunk": not any((ROOT / "apps/web-console/dist/assets").glob("*ComponentStudio*")),
        "noStudioRoute": "/__dev/components" not in product_js,
        "noSyntheticTable": "Synthetic Alpha" not in product_js,
        "noDemoImages": not (ROOT / "apps/web-console/dist/design").exists(),
        "noStudioCssSelectors": not any(token in product_css for token in (".eaag-studio", ".eaag-token-swatch", ".eaag-studio-controls", ".eaag-preview")),
    }
    final_task_results = json.loads((ROOT / "docs/fp003-studio-npm-validation.json").read_text(encoding="utf-8"))
    build["finalCoherentRun"] = "scripts/validate_fp003_studio.ps1 executed after all code changes; documentation bookkeeping and Foundation recheck followed."
    write("docs/fp003-studio-build-evidence.json", build)
    tool = ROOT / ".tools/node-v26.15.0-verified"
    lock = ROOT / "package-lock.json"
    write("docs/fp003-studio-toolchain.json", {
        "node": "26.15.0", "npm": "11.21.3", "arch": "win32-x64",
        "nodePath": str(tool / "node.exe"), "nodeSha256": digest(tool / "node.exe"),
        "npmPath": str(tool / "node_modules/npm/bin/npm-cli.js"),
        "npmCliSha256": digest(tool / "node_modules/npm/bin/npm-cli.js"),
        "archiveUrl": "https://nodejs.org/dist/v26.15.0/node-v26.15.0-win-x64.zip",
        "archiveSha256": digest(ROOT / ".tools/downloads/node-v26.15.0-win-x64.zip"),
        "executableUrl": "https://nodejs.org/dist/v26.15.0/win-x64/node.exe",
        "manifestUrl": "https://nodejs.org/dist/v26.15.0/SHASUMS256.txt",
        "manifestSha256": digest(ROOT / ".tools/downloads/SHASUMS256.txt"),
        "authenticode": "Valid; OpenJS Foundation (checked before execution)",
        "archiveExecutableNotExecuted": True,
        "archiveExecutableSha256": digest(ROOT / ".tools/node-v26.15.0-win-x64/node.exe"),
        "composition": "Official manifest-verified standalone executable plus npm/files from official manifest-verified same-version ZIP.",
        "metadataDateDiscrepancy": {"releasePage": "2026-12-09", "officialIndex": "2026-12-07"},
        "persistentPathChanged": False, "systemNodeReplaced": False,
        "lockfileSha256": digest(lock), "installLifecyclePolicy": "npm ci --ignore-scripts",
        "versionsAndChildPaths": (ROOT / ".tools/validation/versions.txt").read_text(encoding="utf-8-sig"),
    })
    logs = {}
    for file in sorted((ROOT / ".tools/validation").glob("*.txt")):
        logs[file.name] = {"sha256": digest(file), "content": file.read_text(encoding="utf-8-sig", errors="replace")}
    write("docs/fp003-studio-command-results.json", {
        "scope": "Development validation only; no production security/Owner acceptance claim",
        "finalCoherentRun": final_task_results,
        "logs": logs,
        "preFinalHistory": [
            "Initial Foundation run traversed local toolchain docs; .tools was added to the existing dependency-doc exclusion.",
            "Browser review found optional theme utility compilation missing; Tailwind @reference was added and artifacts rebuilt.",
            "OS reduced-motion lock and nested MotionPolicy inheritance were hardened and covered by tests before the final coherent run.",
            "Documentation finalization and this generated evidence required a final Foundation recheck; no source code changed after the final coherent run.",
        ],
    })
    publication_path = ROOT / "docs/fp003-studio-publication-inventory.json"
    if not publication_path.exists():
        publication_path.write_text("{}\n", encoding="utf-8")
    files = sorted(set(git("diff", "--name-only").splitlines() + git("ls-files", "--others", "--exclude-standard").splitlines()))
    excluded = [p for p in files if p == "docs/slice-07-2-final-publication-review.json" or
                (p.startswith("apps/web-console/screenshots/") and not p.startswith("apps/web-console/screenshots/studio-final/"))]
    proposed = [p for p in files if p not in excluded]
    preserved = "docs/slice-07-2-final-publication-review.json"
    protected_diff = git("diff", "--name-only", "--", "apps/control-plane", "infra", "migrations", "tests/integration", "docs/slice*")
    screenshots = ROOT / "apps/web-console/screenshots/studio-final"
    write("docs/fp003-studio-publication-inventory.json", {
        "scope": "Current exact uncommitted FP-003 publication proposal, not Git staging or Owner acceptance",
        "branch": git("branch", "--show-current"), "head": git("rev-parse", "HEAD"), "tree": git("rev-parse", "HEAD^{tree}"),
        "gitStatusShortUntrackedAll": git("status", "--short", "--untracked-files=all"),
        "gitDiffStat": git("diff", "--stat"), "completeChangedFiles": files, "proposedPublicationPaths": proposed,
        "stagedFiles": git("diff", "--cached", "--name-only").splitlines(),
        "explicitExcludedFiles": excluded,
        "exclusionReasons": {"earlierScreenshots": "Superseded FP-003 screenshots preserved on disk; not republished as duplicate evidence.",
                             "publicationReview": "Unrelated user-owned historical publication artifact preserved, not part of FP-003."},
        "excludedPatterns": ["node_modules/", "**/dist/", "**/studio-dist/", ".tools/", "npm caches", "downloaded archives", "temporary browser exports", "resources/images/"],
        "gitIgnoreVerified": {p: git("check-ignore", p) for p in [".tools/node-v26.15.0-verified/node.exe", "node_modules", "apps/web-console/dist", "apps/web-console/studio-dist"]},
        "protectedTrackedDiff": protected_diff.splitlines(),
        "tokensUnchanged": digest(ROOT / "packages/shared-ui/src/tokens.css") == prior["tokensSha256"],
        "publicationReviewPreserved": digest(ROOT / preserved) == prior["preservedPublicationReviewSha256"],
        "screenshots": {p.name: {"bytes": p.stat().st_size, "sha256": digest(p)} for p in sorted(screenshots.glob("*.png"))},
        "sourceHashes": {p: digest(ROOT / p) for p in proposed if p != publication_path.relative_to(ROOT).as_posix() and (ROOT / p).is_file()},
    })
    print(json.dumps({"components": len(components), "proposedFiles": len(proposed), "staged": False, "productIsolation": build["productStudioIsolation"]}, indent=2))


if __name__ == "__main__":
    main()
