"""R02 contracts authored only: no operational validation is authorized here."""

import ast
import inspect
import json
from pathlib import Path, PureWindowsPath

import fp005_bootstrap as bootstrap
import fp005_h04_bootstrap_preflight as preflight
import pytest
from fp005_bootstrap_diagnostics import STEPS, exception_diagnostic, run_step

ROOT = Path(__file__).resolve().parents[2]


def record():
    return {
        "steps": dict.fromkeys(STEPS, "NOT_EXECUTED"),
        "failedStep": None, "diagnostic": None,
        "checks": {"bootstrapReady": False},
        "candidateSha256": "a" * 64, "exitCode": 0,
    }


def test_root_path_and_bootstrap_report_are_distinct_contracts():
    root = bootstrap.resolve_repository_root()
    assert isinstance(root, Path) and root == ROOT
    paths = bootstrap.discover_source_roots(root)
    assert isinstance(paths, tuple) and all(isinstance(item, Path) for item in paths)
    assert paths == bootstrap.authorized_paths(root)
    assert inspect.signature(bootstrap.bootstrap).return_annotation == "dict[str, object]"
    source = inspect.getsource(preflight.run_preflight)
    assert "resolved_root = fp005_bootstrap.bootstrap" not in source
    assert "fp005_bootstrap.resolve_repository_root(root)" in source
    # Windows path operations must retain drive/root, not split on spaces or ':'.
    path = PureWindowsPath(r"E:\Enterprise AI Gateway\scripts\file.py")
    assert path.parents[1] == PureWindowsPath(r"E:\Enterprise AI Gateway")
    assert PureWindowsPath("E:relative").drive == "E:"


def test_all_direct_bootstrap_call_signatures_bind():
    helpers = {
        name: getattr(bootstrap, name) for name in (
            "bootstrap", "authorized_paths", "authorized_path_string", "verify_origins",
            "resolve_repository_root", "discover_source_roots", "validate_layout",
            "reject_shadow_sources", "child_environment", "python_command",
            "load_module_from_path",
        )
    }
    found = set()
    for path in (ROOT / "scripts").glob("*.py"):
        tree = ast.parse(path.read_text("utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            if not isinstance(node.func.value, ast.Name):
                continue
            if node.func.value.id != "fp005_bootstrap" or node.func.attr not in helpers:
                continue
            # Starred command arguments are intentionally accepted by *arguments.
            if any(isinstance(arg, ast.Starred) for arg in node.args):
                assert node.func.attr == "python_command"
                continue
            assert all(keyword.arg is not None for keyword in node.keywords)
            inspect.signature(helpers[node.func.attr]).bind(
                *[object() for _ in node.args],
                **{keyword.arg: object() for keyword in node.keywords},
            )
            found.add(node.func.attr)
    assert {"bootstrap", "child_environment", "python_command"} <= found


def test_unexpected_typeerror_exact_step_location_and_original_chain():
    value = record()
    with pytest.raises(TypeError) as caught:
        run_step(value, "authorized_source_root_discovery", lambda: Path({}))
    diagnostic = exception_diagnostic(
        caught.value, step=value["failedStep"],
        candidate_sha256=value["candidateSha256"], exit_code=1,
    )
    assert diagnostic["exceptionClass"] == "TypeError"
    assert diagnostic["step"] == "authorized_source_root_discovery"
    assert diagnostic["location"]["file"] == (
        "tests/fp005/test_fp005_h04_r02_diagnostics.py"
    )
    assert diagnostic["location"]["line"] > 0
    assert diagnostic["candidateSha256"] == "a" * 64
    assert diagnostic["nativeExitCode"] == 1
    assert value["steps"]["authorized_source_root_discovery"] == "FAIL"
    assert value["steps"]["internal_package_resolution"] == "NOT_EXECUTED"


def test_step_pass_fail_not_executed_not_false_failure():
    value = record()
    assert run_step(value, "interpreter_validation", lambda: 7) == 7
    assert value["steps"]["interpreter_validation"] == "PASS"
    assert set(value["steps"].values()) == {"PASS", "NOT_EXECUTED"}
    with pytest.raises(ValueError):
        run_step(value, "repository_root_resolution", lambda: int("invalid"))
    assert value["steps"]["repository_root_resolution"] == "FAIL"
    assert value["steps"]["dynamic_capability_loading"] == "NOT_EXECUTED"


def test_exception_message_and_cause_context_never_expose_secrets():
    try:
        try:
            raise ValueError("password=TOP_SECRET postgresql://alice:secret@host/db")
        except ValueError as cause:
            raise TypeError(r"C:\private\lab.json credential=PRIVATE_SECRET") from cause
    except TypeError as error:
        result = exception_diagnostic(
            error, step="required_layout_validation",
            candidate_sha256="b" * 64, exit_code=1,
        )
    text = json.dumps(result)
    assert "TOP_SECRET" not in text and "PRIVATE_SECRET" not in text
    assert "postgresql://" not in text and "private" not in text
    assert result["chain"][1]["relation"] == "cause"
    try:
        try:
            raise ValueError("token=secret")
        except ValueError:
            raise RuntimeError("PRIVATE_SECRET") from None
    except RuntimeError as error:
        result = exception_diagnostic(
            error, step="dynamic_capability_loading", candidate_sha256=None, exit_code=1,
        )
    assert result["chain"][1]["relation"] == "context"
    assert "PRIVATE_SECRET" not in json.dumps(result)


def test_serialization_failure_preserves_original_exception_and_native_exit(monkeypatch, tmp_path):
    value = record()
    value["diagnostic"] = {"exceptionClass": "TypeError", "step": "required_layout_validation"}
    value["failedStep"] = "required_layout_validation"
    original = value["diagnostic"]

    def broken(*args, **kwargs):
        raise ValueError("password=DO_NOT_LOG")

    monkeypatch.setattr(preflight.json, "dumps", broken)
    output, code = preflight.publish_evidence(value, 3, tmp_path)
    assert code == 3
    payload = json.loads(output)
    assert payload["diagnostic"] == original
    assert payload["reportingDiagnostic"]["exceptionClass"] == "ValueError"
    assert payload["steps"]["evidence_serialization"] == "FAIL"
    assert payload["failedStep"] == "required_layout_validation"
    assert "DO_NOT_LOG" not in output


def test_success_cannot_survive_reporting_failure(monkeypatch, tmp_path):
    def broken(*args, **kwargs):
        raise OSError("private path")

    value = record()
    monkeypatch.setattr(preflight, "_archive_write", broken)
    output, code = preflight.publish_evidence(value, 0, tmp_path)
    assert code == 1
    assert json.loads(output)["failedStep"] == "evidence_serialization"
    assert json.loads(output)["checks"]["bootstrapReady"] is False


def test_final_encoder_fallback_retains_original_identity(monkeypatch, tmp_path):
    value = record()
    value["diagnostic"] = {"exceptionClass": "TypeError"}
    value["failedStep"] = "required_layout_validation"

    def broken(*args, **kwargs):
        raise ValueError("credential=secret")

    monkeypatch.setattr(preflight.json, "dumps", broken)
    monkeypatch.setattr(preflight.json, "JSONEncoder", broken)
    output, code = preflight.publish_evidence(value, 2, tmp_path)
    payload = json.loads(output)
    assert code == 2 and payload["exitCode"] == 2
    assert payload["originalExceptionClass"] == "TypeError"
    assert payload["failedStep"] == "required_layout_validation"
    assert payload["candidateSha256"] == "a" * 64
    assert "secret" not in output


@pytest.mark.parametrize("target,exception,expected_code", [
    ("required_layout_validation", bootstrap.BootstrapError(
        "BOOTSTRAP_REQUIRED_PACKAGE_MISSING", module="eaag_domain",
    ), 2),
    ("external_dependency_validation", preflight.PreflightError(
        "EXTERNAL_DEPENDENCY_MISSING", "EXTERNAL_DEPENDENCY_NOT_INSTALLED",
        module="sqlalchemy", exit_code=3,
    ), 3),
    ("authorized_source_root_discovery", TypeError("unexpected private content"), 1),
])
def test_failure_step_stops_dependent_actions(monkeypatch, target, exception, expected_code):
    original = preflight.run_step

    def inject(value, name, action):
        if name == "interpreter_validation":
            value["checks"]["interpreterPinned"] = True
            return original(value, name, lambda: None)
        if name == target:
            def fail():
                raise exception
            return original(value, name, fail)
        return original(value, name, action)

    monkeypatch.setattr(preflight, "run_step", inject)
    value, code = preflight.run_preflight()
    assert code == expected_code
    assert value["failedStep"] == target
    assert value["steps"][target] == "FAIL"
    assert value["steps"]["dynamic_capability_loading"] == "NOT_EXECUTED"
    assert "unexpected private content" not in json.dumps(value)


def test_unexpected_interpreter_blocks_dependent_steps(monkeypatch):
    def wrong(*args):
        raise preflight.PreflightError("INTERPRETER_MISMATCH", "PINNED_REQUIRED", exit_code=4)

    monkeypatch.setattr(preflight, "_check_interpreter", wrong)
    value, code = preflight.run_preflight()
    assert code == 4
    assert value["steps"]["interpreter_validation"] == "FAIL"
    assert value["steps"]["repository_root_resolution"] == "NOT_EXECUTED"
    assert value["diagnostic"]["exceptionClass"] == "PreflightError"


def test_dynamic_loader_rejects_unreviewed_module_and_child_env_overrides():
    with pytest.raises(bootstrap.BootstrapError, match="DYNAMIC_PATH_REJECTED"):
        bootstrap.load_module_from_path("unreviewed", "scripts/fp005_owner_validation.py")
    env = bootstrap.child_environment(extra={
        "PYTHONHOME": "foreign", "PYTHONPATH": "foreign", "VIRTUAL_ENV": "foreign",
    })
    assert "PYTHONHOME" not in env and "VIRTUAL_ENV" not in env
    assert env["PYTHONPATH"] == bootstrap.authorized_path_string()


def test_consolidated_owner_script_stops_before_success_and_never_advances():
    source = (ROOT / "scripts/fp005_h04_preflights.ps1").read_text("utf-8")
    assert "@('CandidatePreflight', 'RetainedMigrationPreflight')" in source
    assert source.index("if ($code -ne 0)") < source.index("exit $code")
    assert source.index("exit $code") < source.index("ALL_PREFLIGHT_PHASES_PASSED")
    assert "RetainedAdvance" not in source
    assert source.rstrip().endswith("exit 0")
