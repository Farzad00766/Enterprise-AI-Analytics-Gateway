"""Owner-only raw Ruff gate with five exact, candidate-bound historical exceptions."""

import ast
import hashlib
import json
import subprocess
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
TARGET = "tests/fp004/test_persistence_contract.py"
LEDGER = "docs/fp005-historical-b017-ledger.json"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def assertion_identity(method, statement):
    """Canonical AST identity excludes line shifts but includes assertion body and context."""
    for node in ast.walk(method):
        if isinstance(node, ast.With) and node.lineno <= statement <= node.end_lineno:
            for item in node.items:
                call = item.context_expr
                if (
                    isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                    and call.func.attr == "assertRaises"
                    and len(call.args) == 1 and isinstance(call.args[0], ast.Name)
                    and call.args[0].id == "Exception"
                ):
                    return ast.dump(node, include_attributes=False)
    raise RuntimeError("HISTORICAL_ASSERTION_NOT_FOUND")


def verify_findings(findings, *, manifest, ledger, root=ROOT):
    bindings = {row["path"]: row.get("sha256") for row in manifest["proposedPublication"]}
    if (
        ledger["authorization"] != "R05-OWNER-AUTH-002"
        or ledger["source"] != TARGET
        or len(ledger["exceptions"]) != 5
    ):
        raise RuntimeError("HISTORICAL_AUTHORIZATION_INVALID")
    if bindings.get(LEDGER) != sha(root / LEDGER):
        raise RuntimeError("HISTORICAL_LEDGER_BINDING_MISMATCH")
    if (
        sha(root / TARGET) != ledger["sourceSha256"]
        or bindings.get(TARGET) != ledger["sourceSha256"]
        or sha(root / "pyproject.toml") != ledger["ruffConfigSha256"]
    ):
        raise RuntimeError("HISTORICAL_SOURCE_OR_CONFIG_MISMATCH")
    tree = ast.parse((root / TARGET).read_text("utf-8"))
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
               and node.name == "PostgreSQLContracts")
    methods = {node.name: node for node in cls.body if isinstance(node, ast.FunctionDef)}
    expected = {}
    for entry in ledger["exceptions"]:
        method = methods[entry["method"]]
        reference = ast.parse(entry["assertionSource"]).body[0]
        identity = ast.dump(reference, include_attributes=False)
        matches = [
            node for node in ast.walk(method) if isinstance(node, ast.With)
            and ast.dump(node, include_attributes=False) == identity
        ]
        key = (entry["method"], identity)
        if (
            entry["rule"] != "B017" or entry["class"] != "PostgreSQLContracts"
            or len(matches) != 1 or key in expected
        ):
            raise RuntimeError("HISTORICAL_AST_IDENTITY_MISMATCH")
        expected[key] = (method, matches[0])
    if len(expected) != 5 or len(findings) != 5:
        raise RuntimeError("HISTORICAL_FINDING_SET_MISMATCH")
    seen = set()
    for finding in findings:
        path = Path(finding["filename"]).resolve()
        if path != (root / TARGET).resolve() or finding["code"] != "B017":
            raise RuntimeError("UNEXPECTED_RUFF_FINDING")
        line = finding["location"]["row"]
        matches = [
            key for key, (method, node) in expected.items()
            if node.lineno <= line <= node.end_lineno
            and assertion_identity(method, line) == key[1]
        ]
        if len(matches) != 1 or matches[0] in seen:
            raise RuntimeError("STALE_OR_DUPLICATE_RUFF_FINDING")
        seen.add(matches[0])
    if seen != set(expected):
        raise RuntimeError("UNMATCHED_HISTORICAL_EXCEPTION")
    return {"rawViolationCount": 5, "acceptedHistoricalExceptions": 5,
            "unexpectedViolations": 0, "rawRuffClean": False}


def run_gate(*, env, output_dir):
    import fp005_bootstrap
    from fp005_h04_evidence import verify_candidate

    candidate = verify_candidate(ROOT / "docs/fp005-publication-candidate.json")
    manifest = json.loads((ROOT / "docs/fp005-publication-candidate.json").read_bytes())
    ledger = json.loads((ROOT / LEDGER).read_bytes())
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    invocation = directory / ("ruff-raw-" + uuid4().hex)
    invocation.mkdir(exist_ok=False)
    paths = [row["path"] for row in manifest["proposedPublication"]
             if row["path"].endswith(".py")]
    command = fp005_bootstrap.python_command(
        "-m", "ruff", "check", "--output-format", "json", *paths,
    )
    result = subprocess.run(
        command, cwd=ROOT, env=env, capture_output=True, timeout=300, check=False,
    )
    (invocation / "stdout.json").write_bytes(result.stdout)
    (invocation / "stderr.txt").write_bytes(result.stderr)
    payload = {
        "candidateSha256": candidate, "command": command,
        "rawExitCode": result.returncode, "exitCode": 1,
        "rawStdoutSha256": sha(invocation / "stdout.json"),
        "rawStderrSha256": sha(invocation / "stderr.txt"),
        "rawEvidenceDirectory": str(invocation), "exceptionsAccepted": False,
    }
    try:
        version = subprocess.run(
            fp005_bootstrap.python_command("-m", "ruff", "--version"),
            cwd=ROOT, env=env, capture_output=True, timeout=30, check=False,
        )
        (invocation / "version.stdout").write_bytes(version.stdout)
        (invocation / "version.stderr").write_bytes(version.stderr)
        if version.returncode or version.stdout.decode("ascii").strip() != ledger["ruffVersion"]:
            raise RuntimeError("RUFF_VERSION_MISMATCH")
        if result.returncode != 1 or result.stderr.strip():
            raise RuntimeError("RUFF_RAW_EXECUTION_CONTRACT_FAILED")
        payload.update(verify_findings(
            json.loads(result.stdout), manifest=manifest, ledger=ledger,
        ))
        if verify_candidate(ROOT / "docs/fp005-publication-candidate.json") != candidate:
            raise RuntimeError("CANDIDATE_CHANGED_DURING_RUFF")
        payload.update(exitCode=0, exceptionsAccepted=True,
                       status="RUFF_PASSED_WITH_FIVE_AUTHORIZED_HISTORICAL_EXCEPTIONS")
    except Exception as error:
        payload["status"] = "RUFF_EXCEPTION_VERIFICATION_FAILED"
        payload["errorType"] = type(error).__name__
    (invocation / "verification.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8",
    )
    return payload
