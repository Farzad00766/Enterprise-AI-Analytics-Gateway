"""Source tests for guarded Owner Foundation output integration; no validator run."""

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fp005_owner_validation import (
    FOUNDATION_OUTPUT_FILENAME,
    FOUNDATION_TEMP_RELATIVE,
    FoundationOutputBoundaryError,
    cleanup_foundation_temp_output,
    copy_foundation_evidence,
    prepare_foundation_temp_output,
    run_foundation_gate,
    validate_foundation_output_path,
)


def _root(tmp_path):
    root = tmp_path / "repo"
    (root / "docs").mkdir(parents=True)
    return root.resolve()


def test_prepare_unique_non_historical_repository_local_path(tmp_path):
    root = _root(tmp_path)
    first, created = prepare_foundation_temp_output(root)
    second, _ = prepare_foundation_temp_output(root)
    try:
        assert first != second
        assert first.is_relative_to(root)
        assert first.name == FOUNDATION_OUTPUT_FILENAME
        assert first.parent.parent == root / FOUNDATION_TEMP_RELATIVE
        assert first.parent.name.startswith("foundation-")
        assert "docs" not in first.relative_to(root).parts
        assert first.parent.is_dir() and not first.exists()
    finally:
        cleanup_foundation_temp_output(root, first, created)
        cleanup_foundation_temp_output(root, second)
    assert not first.parent.exists() and not second.parent.exists()


@pytest.mark.parametrize("candidate", [
    "docs/validation-results.json",
    "docs/initialization-report.md",
    "../outside.json",
    ".tools/fp005-owner-validation/not-approved/foundation-results.json",
])
def test_reject_historical_traversal_and_unauthorized_output_paths(tmp_path, candidate):
    root = _root(tmp_path)
    with pytest.raises(FoundationOutputBoundaryError):
        validate_foundation_output_path(root, candidate)


def test_reject_external_absolute_output_path(tmp_path):
    root = _root(tmp_path)
    outside = tmp_path / "outside.json"
    with pytest.raises(FoundationOutputBoundaryError, match="FOUNDATION_OUTPUT_PATH_REJECTED"):
        validate_foundation_output_path(root, outside)


def test_reject_symlink_escape_component(tmp_path, monkeypatch):
    root = _root(tmp_path)
    relative = ".tools/fp005-owner-validation/foundation-test/foundation-results.json"
    linked = root / ".tools"
    original = Path.is_symlink
    monkeypatch.setattr(
        Path, "is_symlink",
        lambda self: self == linked or original(self),
    )
    with pytest.raises(FoundationOutputBoundaryError, match="SYMLINK_REJECTED"):
        validate_foundation_output_path(root, relative)


def test_reject_existing_output_without_overwrite(tmp_path):
    root = _root(tmp_path)
    output, created = prepare_foundation_temp_output(root)
    try:
        output.write_text("{}\n", encoding="utf-8")
        with pytest.raises(FoundationOutputBoundaryError, match="FOUNDATION_OUTPUT_EXISTS"):
            validate_foundation_output_path(root, output.relative_to(root).as_posix())
    finally:
        cleanup_foundation_temp_output(root, output, created)


def test_copy_verified_evidence_preserves_exact_bytes_and_archives_previous(tmp_path):
    root = _root(tmp_path)
    external = tmp_path / "external"
    external.mkdir()
    previous = external / FOUNDATION_OUTPUT_FILENAME
    previous.write_bytes(b"historical-evidence")
    output, created = prepare_foundation_temp_output(root)
    try:
        payload = {"passed": True, "errors": []}
        raw = json.dumps(payload).encode("utf-8")
        output.write_bytes(raw)
        result = copy_foundation_evidence(root, output, external, 0)
        assert result["path"] == str(previous)
        assert result["sha256"] == hashlib.sha256(raw).hexdigest()
        assert previous.read_bytes() == raw
        archived = list(external.glob("foundation-results-*.json"))
        assert len(archived) == 1 and archived[0].read_bytes() == b"historical-evidence"
    finally:
        cleanup_foundation_temp_output(root, output, created)


@pytest.mark.parametrize("raw,exit_code,code", [
    (b"not-json", 0, "FOUNDATION_EVIDENCE_INVALID"),
    (b"[]", 0, "FOUNDATION_EVIDENCE_INVALID"),
    (b'{"passed": true}', 1, "FOUNDATION_EVIDENCE_EXIT_MISMATCH"),
    (b'{"passed": false}', 0, "FOUNDATION_EVIDENCE_EXIT_MISMATCH"),
])
def test_copy_rejects_invalid_or_mismatched_evidence(tmp_path, raw, exit_code, code):
    root = _root(tmp_path)
    external = tmp_path / "external"
    output, created = prepare_foundation_temp_output(root)
    try:
        output.write_bytes(raw)
        with pytest.raises(FoundationOutputBoundaryError, match=code):
            copy_foundation_evidence(root, output, external, exit_code)
        assert not (external / FOUNDATION_OUTPUT_FILENAME).exists()
    finally:
        cleanup_foundation_temp_output(root, output, created)


def _runner(payload, exit_code, *, write=True):
    calls = []

    def run(command, **kwargs):
        calls.append((command, kwargs))
        if write:
            relative = command[command.index("--output") + 1]
            (Path(kwargs["cwd"]) / relative).write_text(
                json.dumps(payload), encoding="utf-8",
            )
        return SimpleNamespace(returncode=exit_code, stdout='{"safe":true}', stderr="")

    return run, calls


def test_run_foundation_gate_positive_temp_copy_cleanup_and_integrity(tmp_path):
    root = _root(tmp_path)
    external = tmp_path / "external"
    runner, runner_calls = _runner({"passed": True, "errors": []}, 0)
    integrity_calls = []
    child = run_foundation_gate(
        root=root, env={}, arguments=["scripts/validate_foundation.py"],
        output_dir=external, python="python", runner=runner,
        integrity_check=lambda: integrity_calls.append(1),
    )
    assert child["exitCode"] == 0
    assert len(runner_calls) == 1 and len(integrity_calls) == 2
    command, kwargs = runner_calls[0]
    relative = command[command.index("--output") + 1]
    assert relative.startswith(FOUNDATION_TEMP_RELATIVE + "/")
    assert kwargs["cwd"] == root
    evidence = Path(child["foundationEvidenceFile"])
    assert evidence == external / FOUNDATION_OUTPUT_FILENAME
    assert json.loads(evidence.read_text("utf-8")) == {"passed": True, "errors": []}
    assert child["foundationEvidenceSha256"] == hashlib.sha256(
        evidence.read_bytes()
    ).hexdigest()
    assert not list((root / FOUNDATION_TEMP_RELATIVE).glob("foundation-*"))


def test_run_foundation_gate_preserves_nonzero_exit_and_evidence(tmp_path):
    root = _root(tmp_path)
    external = tmp_path / "external"
    runner, _ = _runner({"passed": False, "errors": ["safe"]}, 1)
    integrity_calls = []
    child = run_foundation_gate(
        root=root, env={}, arguments=["scripts/validate_foundation.py"],
        output_dir=external, python="python", runner=runner,
        integrity_check=lambda: integrity_calls.append(1),
    )
    assert child["exitCode"] == 1 and len(integrity_calls) == 2
    assert child["stdout"] == '{"safe":true}' and child["stderr"] == ""
    assert json.loads(Path(child["foundationEvidenceFile"]).read_text("utf-8")) == {
        "passed": False, "errors": ["safe"],
    }
    assert not list((root / FOUNDATION_TEMP_RELATIVE).glob("foundation-*"))


def test_run_foundation_gate_parser_error_has_no_evidence_and_cleans_temp(tmp_path):
    root = _root(tmp_path)
    external = tmp_path / "external"
    runner, _ = _runner({}, 2, write=False)
    child = run_foundation_gate(
        root=root, env={}, arguments=["scripts/validate_foundation.py"],
        output_dir=external, python="python", runner=runner,
        integrity_check=lambda: None,
    )
    assert child["exitCode"] == 2 and child["foundationEvidenceFile"] is None
    assert not (external / FOUNDATION_OUTPUT_FILENAME).exists()
    assert not list((root / FOUNDATION_TEMP_RELATIVE).glob("foundation-*"))


def test_run_foundation_gate_post_integrity_failure_still_cleans_temp(tmp_path):
    root = _root(tmp_path)
    external = tmp_path / "external"
    runner, _ = _runner({"passed": True}, 0)
    calls = []

    def integrity():
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("Candidate source mismatch")

    with pytest.raises(RuntimeError, match="Candidate source mismatch"):
        run_foundation_gate(
            root=root, env={}, arguments=["scripts/validate_foundation.py"],
            output_dir=external, python="python", runner=runner,
            integrity_check=integrity,
        )
    assert len(calls) == 2
    assert not (external / FOUNDATION_OUTPUT_FILENAME).exists()
    assert not list((root / FOUNDATION_TEMP_RELATIVE).glob("foundation-*"))
