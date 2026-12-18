"""Source/behavior tests for centralized H04 validation bootstrap hardening.

All subprocess controls are non-operational: no PostgreSQL, Docker, migration,
Ruff, Foundation validator or product test suite is invoked.
"""

import ast
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import fp005_bootstrap
import pytest
from fp005_h04_bootstrap_preflight import (
    EVIDENCE_FILENAME,
    EXTERNAL_DEPENDENCIES,
    _is_internal_module,
)

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
BOOTSTRAP_SOURCE = SCRIPTS / "fp005_bootstrap.py"
PREFLIGHT_SCRIPT = SCRIPTS / "fp005_h04_bootstrap_preflight.py"
ORCHESTRATOR = SCRIPTS / "fp005_h04_owner_validation.ps1"


def _clean_env(**updates):
    env = {
        key: value for key, value in os.environ.items()
        if key not in {
            "PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONINSPECT",
            "VIRTUAL_ENV", "VIRTUAL_ENV_PROMPT",
        }
    }
    env.update({key: str(value) for key, value in updates.items()})
    return env


def _run_code(code, *, cwd, env=None, timeout=60):
    return subprocess.run(
        [sys.executable, "-B", "-c", code],
        cwd=cwd, env=env if env is not None else _clean_env(),
        capture_output=True, text=True, timeout=timeout, check=False,
    )


def _load_prefix():
    return (
        "import importlib.util, pathlib, sys\n"
        f"spec = importlib.util.spec_from_file_location("
        f"'fp005_bootstrap', {str(BOOTSTRAP_SOURCE)!r})\n"
        "b = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(b)\n"
    )


def _layout_root(root):
    root.mkdir(parents=True, exist_ok=True)
    (root / "pyproject.toml").write_text("", encoding="utf-8")
    for relative in fp005_bootstrap.SOURCE_ROOTS:
        if relative != ".":
            (root / relative).mkdir(parents=True, exist_ok=True)
    for package, relative in fp005_bootstrap.INTERNAL_PACKAGES:
        package_dir = root / relative / package
        package_dir.mkdir(parents=True, exist_ok=True)
        (package_dir / "__init__.py").write_text("", encoding="utf-8")
    for relative, filenames in fp005_bootstrap.TOOLING_FILES.items():
        for filename in filenames:
            (root / relative / filename).write_text("", encoding="utf-8")
    return root.resolve()


def test_bootstrap_is_cwd_independent_idempotent_and_inert(tmp_path):
    code = _load_prefix() + (
        "import json, pathlib\n"
        "first = b.bootstrap()\n"
        "second = b.bootstrap()\n"
        "assert first == second\n"
        "assert first['status'] == 'BOOTSTRAP_READY'\n"
        "assert first['repositoryRoot'] == '.'\n"
        "assert first['modulesImported'] is False\n"
        "desired = [str(path) for path in b.authorized_paths()]\n"
        "assert sys.path[:len(desired)] == desired\n"
        "assert all(sys.path.count(path) == 1 for path in desired)\n"
        "assert 'eaag_domain' not in sys.modules\n"
        "assert 'sqlalchemy' not in sys.modules\n"
        "import eaag_domain\n"
        "origins = b.verify_origins()\n"
        "assert origins['eaag_domain']['relativePath'] == "
        "'packages/domain/src/eaag_domain/__init__.py'\n"
        "print(json.dumps(first))\n"
    )
    env = _clean_env(VIRTUAL_ENV=str(tmp_path / "unrelated-active-venv"))
    result = _run_code(code, cwd=tmp_path, env=env)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["status"] == "BOOTSTRAP_READY"

    benign = tmp_path / "benign-pythonpath"
    benign.mkdir()
    result = _run_code(
        code, cwd=tmp_path, env=_clean_env(PYTHONPATH=str(benign)),
    )
    assert result.returncode == 0, result.stderr


def test_bootstrap_rejects_shadow_sources_and_foreign_loaded_origins(tmp_path):
    fake = tmp_path / "shadow"
    (fake / "eaag_domain").mkdir(parents=True)
    (fake / "eaag_domain" / "__init__.py").write_text("", encoding="utf-8")
    (fake / "fp005_capacity_support.py").write_text("", encoding="utf-8")
    code = _load_prefix() + (
        "import json\n"
        "try:\n"
        "    b.bootstrap()\n"
        "except b.BootstrapError as error:\n"
        "    print(json.dumps({'reason': error.reason, 'module': error.module}))\n"
        "    raise SystemExit(2)\n"
        "raise SystemExit(0)\n"
    )
    for module_name in ("eaag_domain", "fp005_capacity_support"):
        if module_name != "eaag_domain":
            (fake / "eaag_domain" / "__init__.py").unlink()
            (fake / "eaag_domain").rmdir()
        result = _run_code(
            code, cwd=tmp_path, env=_clean_env(PYTHONPATH=str(fake)),
        )
        assert result.returncode == 2, result.stderr
        assert json.loads(result.stdout) == {
            "reason": "BOOTSTRAP_SHADOW_SOURCE_REJECTED",
            "module": module_name,
        }

    foreign = tmp_path / "foreign_eaag_domain.py"
    foreign.write_text("", encoding="utf-8")
    code = _load_prefix() + (
        "import json, types\n"
        f"module = types.ModuleType('eaag_domain')\n"
        f"module.__file__ = {str(foreign)!r}\n"
        "sys.modules['eaag_domain'] = module\n"
        "try:\n"
        "    b.bootstrap()\n"
        "except b.BootstrapError as error:\n"
        "    print(json.dumps({'reason': error.reason, 'module': error.module}))\n"
        "    raise SystemExit(2)\n"
        "raise SystemExit(0)\n"
    )
    result = _run_code(code, cwd=tmp_path)
    assert result.returncode == 2, result.stderr
    assert json.loads(result.stdout) == {
        "reason": "BOOTSTRAP_MODULE_ORIGIN_REJECTED",
        "module": "eaag_domain",
    }


def test_layout_validation_rejects_missing_directories_and_entries(tmp_path):
    root = _layout_root(tmp_path / "layout")
    assert fp005_bootstrap.validate_layout(root) == root
    package = root / "packages/domain/src/eaag_domain"
    entry = package / "__init__.py"
    original = entry.read_bytes()
    entry.unlink()
    with pytest.raises(fp005_bootstrap.BootstrapError) as caught:
        fp005_bootstrap.validate_layout(root)
    assert caught.value.reason == "BOOTSTRAP_PACKAGE_ENTRY_MISSING"
    assert caught.value.module == "eaag_domain"
    entry.write_bytes(original)
    (root / "tests/context/context_fixtures.py").unlink()
    (root / "tests/context").rmdir()
    with pytest.raises(fp005_bootstrap.BootstrapError) as caught:
        fp005_bootstrap.validate_layout(root)
    assert caught.value.reason == "BOOTSTRAP_REQUIRED_DIRECTORY_MISSING"
    assert caught.value.module == "tests/context"


def test_dynamic_capability_loading_and_origins_are_authorized(tmp_path):
    code = _load_prefix() + (
        "import importlib, json\n"
        "b.bootstrap()\n"
        "support = importlib.import_module('fp005_capacity_support')\n"
        "first = support.capability_module()\n"
        "second = support.capability_module()\n"
        "assert first.__file__ == second.__file__\n"
        "relative = pathlib.Path(first.__file__).resolve().relative_to(b.ROOT).as_posix()\n"
        "assert relative == 'tests/eng_lab/test_fp005_lab_capability.py'\n"
        "origins = b.verify_origins()\n"
        "assert origins['fp005_capacity_support']['relativePath'] == "
        "'scripts/fp005_capacity_support.py'\n"
        "assert origins['eaag_persistence']['relativePath'] == "
        "'packages/persistence/src/eaag_persistence/__init__.py'\n"
        "assert hasattr(first, 'CapabilityCase')\n"
        "print(json.dumps({'capability': relative, 'originCount': len(origins)}))\n"
    )
    result = _run_code(code, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["capability"] == (
        "tests/eng_lab/test_fp005_lab_capability.py"
    )


def test_child_environment_and_subprocess_interpreter_consistency(tmp_path):
    base = _clean_env(
        PYTHONPATH="untrusted-inherited-path",
        PYTHONHOME="untrusted-python-home",
        VIRTUAL_ENV=str(tmp_path / "unrelated-active-venv"),
        EAAG_TEST_FLAG="preserved",
    )
    env = fp005_bootstrap.child_environment(
        base=base, extra={"EAAG_RUN": "owned-fp005-s06"},
    )
    assert env["PYTHONPATH"] == fp005_bootstrap.authorized_path_string()
    assert env["PYTHONDONTWRITEBYTECODE"] == "1"
    assert env["PYTHONNOUSERSITE"] == "1"
    assert env["EAAG_RUN"] == "owned-fp005-s06"
    assert env["EAAG_TEST_FLAG"] == "preserved"
    for removed in ("PYTHONHOME", "VIRTUAL_ENV", "VIRTUAL_ENV_PROMPT"):
        assert removed not in env
    command = fp005_bootstrap.python_command(
        "-c",
        "import fp005_bootstrap, eaag_domain, json; "
        "fp005_bootstrap.bootstrap(); "
        "print(json.dumps({'exe': __import__('sys').executable, "
        "'origin': fp005_bootstrap.verify_origins()['eaag_domain']}))",
    )
    assert command[0] == sys.executable and command[1] == "-B"
    result = subprocess.run(
        command, cwd=tmp_path, env=env, capture_output=True, text=True,
        timeout=60, check=False,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert Path(payload["exe"]).resolve() == Path(sys.executable).resolve()
    assert payload["origin"]["relativePath"] == (
        "packages/domain/src/eaag_domain/__init__.py"
    )


def test_preflight_pass_writes_sanitized_candidate_bound_evidence(tmp_path):
    out = tmp_path / "evidence"
    manifest = ROOT / "docs/fp005-publication-candidate.json"
    result = subprocess.run(
        [
            sys.executable, "-B", str(PREFLIGHT_SCRIPT),
            "--candidate-manifest", str(manifest),
            "--output-dir", str(out),
        ],
        cwd=tmp_path, env=_clean_env(), capture_output=True, text=True,
        timeout=120, check=False,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["status"] == "H04_BOOTSTRAP_PREFLIGHT_PASS"
    assert payload["classification"] == "BOOTSTRAP_READY"
    evidence = json.loads((out / EVIDENCE_FILENAME).read_text("utf-8"))
    assert evidence["status"] == "H04_BOOTSTRAP_PREFLIGHT_PASS"
    assert evidence["candidateSha256"] == hashlib.sha256(manifest.read_bytes()).hexdigest()
    assert evidence["interpreter"]["matchesExpected"] is True
    assert evidence["interpreter"]["subprocessConsistent"] is True
    assert evidence["interpreter"]["subprocessExecutableRelative"] == (
        ".venv-fp005/Scripts/python.exe"
    )
    assert evidence["checks"]["bootstrapReady"] is True
    assert evidence["requiredPackageOrigins"]["eaag_domain"] == (
        "packages/domain/src/eaag_domain/__init__.py"
    )
    assert evidence["dynamicCapability"]["originAuthorized"] is True
    assert evidence["databaseDockerMigrationAccess"] is False
    assert evidence["operationalExecutionPerformed"] is False
    assert evidence["productionAllowed"] is False
    assert evidence["formalAcceptanceIssued"] is False
    raw = json.dumps(evidence)
    assert "LOCALAPPDATA" not in raw and "password" not in raw.lower()
    assert "postgresql://" not in raw and "postgresql+psycopg" not in raw


def test_preflight_distinguishes_external_dependency_from_internal_resolution(tmp_path):
    manifest = ROOT / "docs/fp005-publication-candidate.json"
    out = tmp_path / "external"
    result = subprocess.run(
        [
            sys.executable, "-B", "-c",
            "import sys; sys.path.insert(0, sys.argv.pop(1)); "
            "import fp005_h04_bootstrap_preflight as p; "
            "original=p.importlib.util.find_spec; "
            "p.importlib.util.find_spec=lambda name: "
            "None if name in p.EXTERNAL_DEPENDENCIES else original(name); "
            "raise SystemExit(p.main())",
            str(SCRIPTS),
            "--candidate-manifest", str(manifest),
            "--output-dir", str(out),
        ],
        cwd=tmp_path, env=_clean_env(), capture_output=True, text=True,
        timeout=120, check=False,
    )
    assert result.returncode == 3, result.stderr
    payload = json.loads(result.stdout)
    assert payload["classification"] == "EXTERNAL_DEPENDENCY_MISSING"
    assert payload["failedModule"] in EXTERNAL_DEPENDENCIES
    assert set(payload["missingExternalDependencies"]) == set(EXTERNAL_DEPENDENCIES)
    evidence = json.loads((out / EVIDENCE_FILENAME).read_text("utf-8"))
    assert evidence["classification"] == "EXTERNAL_DEPENDENCY_MISSING"
    assert evidence["externalDependencies"]["sqlalchemy"]["present"] is False

    fake = tmp_path / "fake-shadow"
    (fake / "eaag_domain").mkdir(parents=True)
    (fake / "eaag_domain" / "__init__.py").write_text("", encoding="utf-8")
    internal_out = tmp_path / "internal"
    result = subprocess.run(
        [
            sys.executable, "-B", str(PREFLIGHT_SCRIPT),
            "--candidate-manifest", str(manifest),
            "--output-dir", str(internal_out),
            "--expected-interpreter", sys.executable,
        ],
        cwd=tmp_path, env=_clean_env(PYTHONPATH=str(fake)),
        capture_output=True, text=True, timeout=120, check=False,
    )
    assert result.returncode == 2, result.stderr
    payload = json.loads(result.stdout)
    assert payload["classification"] == "INTERNAL_PACKAGE_RESOLUTION_FAILURE"
    assert payload["reasonCode"] == "BOOTSTRAP_SHADOW_SOURCE_REJECTED"
    assert payload["failedModule"] == "eaag_domain"
    assert payload["missingExternalDependencies"] == []


def test_bootstrap_module_has_no_db_docker_or_filesystem_mutation(tmp_path):
    source = BOOTSTRAP_SOURCE.read_text("utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported.isdisjoint({
        "subprocess", "socket", "sqlalchemy", "alembic", "psycopg",
        "psycopg2", "requests", "docker",
    })
    attributes = {
        node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)
    }
    assert attributes.isdisjoint({
        "write_text", "write_bytes", "mkdir", "unlink", "rename", "replace",
        "rmdir", "touch",
    })
    code = _load_prefix() + (
        "before = sorted(path.name for path in pathlib.Path.cwd().iterdir())\n"
        "b.bootstrap()\n"
        "b.verify_origins()\n"
        "environment = b.child_environment()\n"
        "b.python_command('-c', 'pass')\n"
        "after = sorted(path.name for path in pathlib.Path.cwd().iterdir())\n"
        "assert before == after\n"
        "assert 'eaag_domain' not in sys.modules\n"
        "assert 'sqlalchemy' not in sys.modules\n"
        "assert environment['PYTHONPATH'] == b.authorized_path_string()\n"
        "print('INERT_OK')\n"
    )
    # Inject blockers before loading the module to prove no runtime side effects.
    blocker_prefix = (
        "import sys, types\n"
        "def blocked(*args, **kwargs):\n"
        "    raise RuntimeError('forbidden operational access')\n"
        "sys.modules['subprocess'] = types.SimpleNamespace("
        "run=blocked, Popen=blocked, check_output=blocked, check_call=blocked)\n"
        "sys.modules['socket'] = types.SimpleNamespace("
        "socket=blocked, create_connection=blocked)\n"
    )
    result = _run_code(blocker_prefix + code, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "INERT_OK"


def test_preflight_has_no_docker_database_or_migration_execution():
    source = PREFLIGHT_SCRIPT.read_text("utf-8")
    for forbidden in (
        "create_engine", ".engine(", ".docker(", "psycopg.connect",
        "alembic.command", "context.run_migrations",
    ):
        assert forbidden not in source
    tree = ast.parse(source)
    assert not any(
        isinstance(node, ast.Import) and any(
            alias.name == "subprocess" for alias in node.names
        ) for node in ast.walk(tree)
    )
    assert _is_internal_module("eaag_domain") is True
    assert _is_internal_module("fp005_capacity_support") is True
    assert _is_internal_module("sqlalchemy") is False


def test_h04_entry_points_use_central_bootstrap_before_internal_imports():
    for relative in (
        "scripts/fp005_capacity_support.py",
        "scripts/fp005_development_lab.py",
        "scripts/fp005_final_lab.py",
        "scripts/fp004_final_lab.py",
        "scripts/fp005_capacity_validation.py",
        "scripts/fp005_final_capacity.py",
        "scripts/fp005_retained_migration.py",
        "scripts/fp005_final_profile_plugin.py",
        "scripts/fp005_owner_validation.py",
        "scripts/fp005_validation_resume.py",
    ):
        source = (ROOT / relative).read_text("utf-8")
        assert "import fp005_bootstrap" in source, relative
        assert "fp005_bootstrap.bootstrap()" in source, relative
        bootstrap_index = source.index("fp005_bootstrap.bootstrap()")
        for marker in (
            'importlib.import_module("eaag_', 'importlib.import_module("fp005_',
            "sys.path.insert", "sys.path[:0]",
        ):
            if marker in source:
                assert bootstrap_index < source.index(marker), relative
    adapter_source = (ROOT / "scripts/fp004_migration_adapter.py").read_text("utf-8")
    assert "import fp005_migration_adapter as common" in adapter_source
    plugin_source = (ROOT / "scripts/fp005_final_profile_plugin.py").read_text("utf-8")
    assert plugin_source.index("fp005_bootstrap.bootstrap()") < plugin_source.index(
        'importlib.import_module("fp005_development_lab")',
    )


def test_powershell_orchestrator_hardening_and_phase_order():
    source = ORCHESTRATOR.read_text("utf-8").replace("\r\n", "\n")
    assert "Join-Path $root '.venv-fp005\\Scripts\\python.exe'" in source
    assert "[System.IO.Path]::GetFullPath" in source
    assert "Test-Path -LiteralPath $python -PathType Leaf" in source
    assert "sys.prefix" in source and "sys.executable" in source
    assert "VIRTUAL_ENV" in source and "PYTHONPATH" in source
    assert "PYTHONHOME" in source and "Remove-Item \"Env:$name\"" in source
    assert "exit $code" in source
    assert "Assert-Candidate" in source and "Invoke-BootstrapPreflight" in source
    assert source.index("Assert-Candidate\nInvoke-BootstrapPreflight") < source.index(
        "if ($Phase -eq 'CandidatePreflight')",
    )
    assert "fp005_h04_bootstrap_preflight.py" in source
    assert "CANDIDATE_PREFLIGHT_PASS" in source
    assert "classification = $classification" in source
    assert "missingExternalDependencies = $missing" in source
    assert "OWNER_BOOTSTRAP_PREFLIGHT_FAILED" in source
    assert "child_environment" not in source
    assert "throw " not in source
    for token in (
        "ADVANCE-RETAINED-FP005-007-TO-008-001",
        "CREATE-FINAL-FP005-LAB-001",
        "CREATE-FINAL-FP004-LAB-001",
        "CREATE-CAPACITY-FP005-LAB-001",
        "HISTORICAL-CAPACITY-CHARACTERIZATION-001",
        "DESTROY-CAPACITY-FP005-LAB-001",
    ):
        assert token in source


def test_h04_validation_remains_full_security_a_c_required():
    contract = (
        ROOT / "docs/13-development/fp-005-s06-evidence-bound-resume-contract.md"
    ).read_text("utf-8")
    assert "FULL_SECURITY_A_C_REQUIRED" in contract
    decisions = (
        ROOT / "docs/13-development/fp-005-s06-audit-decisions.md"
    ).read_text("utf-8")
    assert "S06-AD-065" in decisions
    assert "FULL_SECURITY_A_C_REQUIRED" in (
        ROOT / "docs/13-development/open-issues-and-validation.md"
    ).read_text("utf-8")
