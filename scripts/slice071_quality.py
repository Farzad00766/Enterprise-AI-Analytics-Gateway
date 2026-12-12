"""QF-07-001 comparison with a restricted read-only Git archive export."""

import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PUBLISHED = "13b7250c0320189fdebb45dae426c60f97d92441"
INPUTS = (
    "pyproject.toml",
    "packages",
    "apps",
    "scripts",
    "tests",
    "infrastructure/database/migrations",
)
COMMANDS = (
    ("ruff", ("ruff", "check", "--output-format=json", ".")),
    ("format", ("ruff", "format", "--check", ".")),
    ("mypy", ("mypy", "--no-incremental")),
)
DESCRIPTIONS = {
    "E501": "Line exceeds configured limit",
    "F811": "Repeated declaration or import",
    "I001": "Import ordering or layout",
    "UP038": "Union syntax preferred",
    "arg-type": "Function argument type mismatch",
    "format": "File differs from configured formatter output",
}


def relative(path, root):
    value = Path(path)
    if value.is_absolute():
        value = value.relative_to(root)
    return value.as_posix()


def analyze(root):
    findings, exits = [], {}
    for tool, command in COMMANDS:
        run = subprocess.run(
            [sys.executable, "-m", *command],
            cwd=root,
            capture_output=True,
            check=False,
            encoding="utf-8",
        )
        exits[tool] = run.returncode
        if run.returncode not in {0, 1}:
            raise RuntimeError("Quality invocation failed before diagnostic reconciliation")
        if tool == "ruff":
            findings.extend(
                (
                    tool,
                    relative(item["filename"], root),
                    item["location"]["row"],
                    item["location"]["column"],
                    item["code"],
                )
                for item in json.loads(run.stdout)
            )
        elif tool == "format":
            paths = re.findall(r"^Would reformat: (.+)$", run.stdout + run.stderr, re.M)
            findings.extend((tool, relative(path, root), 0, 0, "format") for path in paths)
        else:
            matches = re.findall(r"^([^:\n]+):(\d+): error: .*?\[([a-z-]+)\]$", run.stdout, re.M)
            findings.extend(
                (tool, relative(path, root), int(line), 0, code) for path, line, code in matches
            )
            if run.returncode and not matches:
                raise RuntimeError("Type checker findings could not be reconciled")
        if bool(run.returncode) != any(row[0] == tool for row in findings):
            raise RuntimeError("Diagnostic count disagrees with tool result")
    counts = Counter(findings)
    return {
        (*item, occurrence) for item, count in counts.items() for occurrence in range(1, count + 1)
    }, exits


def fingerprints(root, names):
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in names}


def compare():
    archive = subprocess.check_output(
        ["git", "archive", "--format=tar", PUBLISHED, *INPUTS], cwd=ROOT
    )
    with TemporaryDirectory(prefix="eaag071-quality-") as directory:
        baseline = Path(directory)
        with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
            bundle.extractall(baseline, filter="data")
        original, original_exits = analyze(baseline)
        (baseline / "pyproject.toml").write_bytes((ROOT / "pyproject.toml").read_bytes())
        equivalent, equivalent_exits = analyze(baseline)
        current, current_exits = analyze(ROOT)
        exported = fingerprints(baseline, {item[1] for item in original | equivalent})
        # Git archive can apply working-tree line endings. Compare the committed blob
        # separately and retain both fingerprints without rewriting either source.
        old_sha = {
            name: hashlib.sha256(
                subprocess.check_output(
                    ["git", "cat-file", "blob", f"{PUBLISHED}:{name}"], cwd=ROOT
                )
            ).hexdigest()
            for name in exported
        }
        new_sha = fingerprints(ROOT, {item[1] for item in current})
    rows = []
    for identity in sorted(original | equivalent | current):
        tool, path, line, column, code, occurrence = identity
        if (identity in original) != (identity in equivalent):
            classification = "configuration-induced"
        elif identity in original and identity in current:
            classification = (
                "historical unchanged"
                if old_sha[path] == new_sha[path]
                else "unresolved comparison"
            )
        elif identity in original:
            classification = "historical resolved"
        else:
            classification = "new Slice 07.1 regression"
        rows.append(
            {
                "tool": tool,
                "baselinePath": path if path in old_sha else None,
                "currentPath": path if path in new_sha else None,
                "line": line,
                "column": column,
                "code": code,
                "occurrence": occurrence,
                "description": DESCRIPTIONS.get(code, "Tool diagnostic"),
                "baselineSha256": old_sha.get(path),
                "archiveSha256": exported.get(path),
                "currentSha256": new_sha.get(path),
                "baselinePresence": identity in original,
                "equivalentBaselinePresence": identity in equivalent,
                "currentPresence": identity in current,
                "classification": classification,
                "disposition": "Separate historical remediation"
                if classification.startswith("historical")
                else "Investigate before accepting the candidate",
            }
        )
    return {
        "commands": {name: ["python", "-m", *command] for name, command in COMMANDS},
        "versions": {"ruff": version("ruff"), "mypy": version("mypy")},
        "publishedExitCodes": original_exits,
        "equivalentConfigurationExitCodes": equivalent_exits,
        "currentExitCodes": current_exits,
        "findings": rows,
        "passed": all(row["classification"] == "historical unchanged" for row in rows),
    }
