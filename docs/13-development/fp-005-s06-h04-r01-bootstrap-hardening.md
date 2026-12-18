# FP005-S06-H04-R01 validation-harness bootstrap hardening

Status: **FP005-S06-H04-R01_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Source-only validation tooling change; no operational execution by the agent.
Gate A BLOCKED, Production DISABLED, S07/S08/FP006 NOT_STARTED. No new
migration (`fp005_009` is not created); product Audit, canonical digest,
`platform_chain_state`, `fp005_008`, historical migrations, privilege
envelopes, RLS/FORCE RLS, Audit guards, Identity/Management authorization and
organization capacity semantics are unchanged. `FULL_SECURITY_A_C_REQUIRED`
remains in force for the H04 product/migration delta.

## Preserved original Owner evidence

The failed Owner attempt on candidate
`57c1092ae32b9286fab9ac1bcfeb38a93dc49a97cc748c725feaac13a9ffb2af` is
preserved as a failed prerequisite, not relabeled as PASS:

- `CandidatePreflight` / candidate integrity: PASS.
- `RetainedMigrationPreflight`: FAILED with native exit `1`.
- Failure: `ModuleNotFoundError: No module named 'eaag_domain'` after chain
  `fp005_h04_owner_validation.ps1 -> fp005_retained_migration.py ->
  fp005_capacity_support.py -> eaag_domain.audit`.
- Migration `fp005_008` was not reached; no retained-lab advance occurred.

The pre-R01 manifest is preserved byte-for-byte as
`docs/fp005-s06-h04-r01-starting-candidate.json` (SHA256 `57c1092a...`).
Evidence-bound resume cannot skip H04 product validation: no successful H04
product evidence exists, and product/migration changes remain red-classified.

## H04 inventory (before R01)

### Entry points and import behavior

| Entry point | Existing bootstrap convention | Internal imports/dynamic loading |
|---|---|---|
| `scripts/fp005_h04_owner_validation.ps1` | `Join-Path $root '.venv-fp005\\Scripts\\python.exe'`; sets `PYTHONDONTWRITEBYTECODE` | Invokes H04 Python scripts; threw generic error losing native exit code |
| `scripts/fp005_retained_migration.py` | Adds `ROOT/scripts` to `sys.path` | Dynamic `fp005_development_lab`, `fp005_capacity_support`, `fp005_owner_validation`; `capacity_support` imports `eaag_domain` at module load |
| `scripts/fp005_capacity_support.py` | None; `ROOT` from `__file__` | Module-level `eaag_domain.*` imports; `capability_module()` loads `tests/eng_lab/test_fp005_lab_capability.py` via `spec_from_file_location` |
| `scripts/fp005_final_lab.py` | Adds `ROOT/scripts`; constructs `PYTHONPATH` for pytest with `sys.executable` | Dynamic lab/profile/adapter modules; profile applied on import |
| `scripts/fp004_final_lab.py` | Adds `ROOT/scripts`; constructs `PYTHONPATH` for pytest with `sys.executable` | Module-level SQLAlchemy imports; dynamic profile/adapter modules |
| `scripts/fp005_capacity_validation.py` | Adds `ROOT/scripts`; constructs `PYTHONPATH` for pytest with `sys.executable` | Dynamic lab/profile/final-lab/adapter/support; applies capacity profile |
| `scripts/fp005_final_capacity.py` | Adds `ROOT/scripts`; constructs `PYTHONPATH` with `sys.executable` | Dynamic lab/final-lab modules |
| `scripts/fp005_owner_validation.py` | Builds `PYTHONPATH` and prepends `sys.path`; subprocesses use `sys.executable` | Dynamic `fp005_development_lab`, `fp005_capability_fixture`, `fp005_owner_validation` self; invokes pytest/tests |
| `scripts/fp005_validation_resume.py` | Adds `scripts`; builds `PYTHONPATH`; subprocesses use `sys.executable` | Dynamic owner import and gates |
| `scripts/fp005_final_profile_plugin.py` | None | Imports `fp005_development_lab`/`fp005_final_profile` before collection |
| `scripts/fp005_h04_evidence.py` | None | Stdlib-only candidate integrity/acceptance aggregator; intentionally independent of source bootstrap so candidate validation works even if bootstrap fails |
| `scripts/fp005_migration_adapter.py`, `scripts/fp004_migration_adapter.py` | Added `scripts` path where needed | SQLAlchemy + adapter cross-import; no `eaag_*` imports |
| Test entry modules (`tests/eng_lab`, `tests/final_lab`, `tests/fp005`, `tests/fp004/test_persistence_contract.py`) | Relied on harness `PYTHONPATH`/pytest path insertion | Module-level `eaag_*`, `fp005_*`, fixture and profile imports |

### Authorized internal source roots and external dependencies

- Authorized roots: repository root (test-support imports), `scripts`,
  `apps/control-plane/src`, `tests/context`, `tests/policy`, `tests/unit`, and
  `packages/{application,domain,identity-adapters,persistence,policy-engine}/src`.
- Packages: `eaag_domain`, `eaag_application`, `eaag_persistence`,
  `eaag_identity_adapters`, `eaag_policy_engine`, `eaag_control_plane`.
- External validation/runtime dependencies for H04 entry points: `alembic`,
  `sqlalchemy`, `psycopg`, `pytest` (plus transitive packages already in the
  pinned `.venv-fp005`); `argon2` is used by identity adapter security modules
  when those product modules are imported by tests. No dependency installation
  was added or authorized by R01.
- Dynamic loading sites: `fp005_capacity_support.capability_module()` loading
  `tests/eng_lab/test_fp005_lab_capability.py`; importlib-based entry modules
  listed above; test profile plugin; test modules loaded by pytest.
- Existing active-venv and inherited-`PYTHONPATH` risk: scripts relied on ad hoc
  path insertion and harness-provided `PYTHONPATH`; the PowerShell wrapper did
  not sanitize `VIRTUAL_ENV`/`PYTHONHOME`/`PYTHONPATH`, did not verify the
  pinned interpreter, and threw a generic error that changed native exit codes.

## R01 centralized bootstrap

`scripts/fp005_bootstrap.py` is the single inert bootstrap module (importing it
does not run bootstrap):

- Resolves repository root from `Path(__file__).resolve().parents[1]` and
  validates `pyproject.toml` marker plus required roots/packages/tooling files.
- Rejects missing directories, missing `__init__.py`/required files, symlink/
  junction roots, non-repository paths, controlled-name shadow sources on
  `sys.path` (including inherited `PYTHONPATH` or unrelated venv paths), and
  already-loaded internal modules whose `__file__`/`__path__` is outside the
  authorized source root.
- Deterministically prepends authorized roots, removes duplicate authorized
  entries, is idempotent, validates loaded origins, and performs no database,
  Docker, migration, network, subprocess or filesystem mutation.
- Provides sanitized child environment construction (`PYTHONPATH` reset to
  authorized roots; `PYTHONHOME`, `PYTHONPATH`, `PYTHONSTARTUP`,
  `PYTHONINSPECT`, `VIRTUAL_ENV`, `VIRTUAL_ENV_PROMPT` removed;
  `PYTHONDONTWRITEBYTECODE=1`; `PYTHONNOUSERSITE=1`) and a pinned child command
  helper using the current `sys.executable` with `-B`.
- Provides `load_module_from_path` for authorized dynamic module loading with
  post-load origin verification.

H04 entry modules call `fp005_bootstrap.bootstrap()` before internal package
imports; `fp005_capacity_support.capability_module()` loads the capability test
module through the centralized loader. `fp005_h04_evidence.py` remains
stdlib-only so candidate integrity validation is preserved independently and
still runs first in the orchestrator.

## PowerShell orchestrator hardening

`scripts/fp005_h04_owner_validation.ps1` now:

- Resolves root from `$PSScriptRoot`, verifies repository markers and required
  scripts, pins the explicit `.venv-fp005\Scripts\python.exe` path, checks its
  existence and executes an isolated probe confirming `sys.executable`,
  `sys.prefix`, and Python 3.12.
- Clears `PYTHONHOME`, `PYTHONPATH`, `PYTHONSTARTUP`, `PYTHONINSPECT`,
  `VIRTUAL_ENV`, and `VIRTUAL_ENV_PROMPT`; sets `PYTHONDONTWRITEBYTECODE=1` and
  `PYTHONNOUSERSITE=1`; an active unrelated venv cannot override the pinned
  interpreter.
- Resolves relative script paths against the repository root (cwd independent),
  invokes only the explicit interpreter, preserves native nonzero exit codes
  (`exit $code`), emits sanitized JSON failure summaries, and uses
  `Stop-Orchestrator` instead of raw PowerShell throws.
- Runs `Assert-Candidate` (existing `fp005_h04_evidence.py --verify-candidate`;
  unchanged candidate integrity validation) first, then
  `Invoke-BootstrapPreflight` before every phase, including
  `CandidatePreflight`; `CANDIDATE_PREFLIGHT_PASS` is printed only after both
  candidate integrity and bootstrap readiness pass.

## Non-operational preflight

`scripts/fp005_h04_bootstrap_preflight.py` runs before operational phases,
performs no DB/Docker/migration/test/foundation execution, writes sanitized
evidence to `%LOCALAPPDATA%\Temp\opencode\fp005-h04-evidence\bootstrap-preflight-results.json`
(archiving prior copies), and prints one JSON record. It records candidate
SHA256, interpreter identity, authorized roots, package/module origins,
declared external dependencies and versions, entry-point readiness, dynamic
capability loading, checks, and false operational/production flags.

Classifications and exit codes:

| Classification | Exit | Meaning |
|---|---|---|
| `BOOTSTRAP_READY` | `0` | All layout/origin/interpreter/dependency/entry/dynamic checks pass |
| `INTERNAL_PACKAGE_RESOLUTION_FAILURE` | `2` | Missing/shadowed/unauthorized internal source or internal import failure |
| `EXTERNAL_DEPENDENCY_MISSING` | `3` | Declared external dependency (for example `sqlalchemy`, `pytest`, `alembic`, `psycopg`) absent from pinned interpreter |
| `INTERPRETER_MISMATCH` | `4` | Wrong interpreter/prefix/version |
| `BOOTSTRAP_PREFLIGHT_FAILURE` / `BOOTSTRAP_ENTRY_POINT_FAILURE` | `1`/`2` | Other sanitized preflight/entry-point syntax or layout failures |

The PowerShell preflight wrapper captures only sanitized stdout/evidence and
includes classification, failed module, and missing external dependency names in
its failure summary while preserving the native exit code. The H04 aggregator
now includes candidate-bound `bootstrapPreflight` evidence as a prerequisite
criterion (`NOT_EXECUTED` until Owner runs it), never as acceptance.

## Tests authored (not executed by agent)

`tests/fp005/test_fp005_h04_bootstrap.py` covers cwd independence, repeated
bootstrap, inert import/no DB-Docker-filesystem mutation, shadow-source and
foreign loaded-module rejection, missing directory/entry layout rejection,
authorized package and dynamic capability origins, unrelated active venv and
inherited/unset `PYTHONPATH`, sanitized child environment and subprocess
interpreter consistency, preflight evidence binding/sanitization, external
dependency versus internal failure classification, entry-point bootstrap use,
PowerShell hardening/phase order, and retained full SECURITY -> A -> C
requirement. `tests/fp005/test_fp005_h04_bootstrap.py` is included in
`scripts/fp005_owner_validation.py` `FOCUSED_SOURCE_TESTS` and
`scripts/fp005_validation_resume.py` tooling allowlists.

## Owner commands

Run `CandidatePreflight` (candidate integrity + bootstrap preflight), then
`RetainedMigrationPreflight`; stop on any failure and return sanitized evidence:

```powershell
Set-Location 'E:\Enterprise AI Gateway'
& .\scripts\fp005_h04_owner_validation.ps1 -Phase CandidatePreflight
if ($LASTEXITCODE -ne 0) { throw 'Candidate/bootstrap preflight failed; return evidence.' }

& .\scripts\fp005_h04_owner_validation.ps1 -Phase RetainedMigrationPreflight
if ($LASTEXITCODE -ne 0) { throw 'Retained migration preflight failed; return evidence.' }
```

Expected preflight evidence: exit `0`, status `H04_BOOTSTRAP_PREFLIGHT_PASS`,
classification `BOOTSTRAP_READY`, cwd-independent roots, package origins under
`packages/domain/src`, external dependencies present, and no DB/Docker/migration
execution. After the bootstrap prerequisite passes, run the remaining H04
operational phases with their explicit tokens; `FULL_SECURITY_A_C_REQUIRED`
remains mandatory and no evidence-bound resume skip is authorized.
