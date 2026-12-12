# Contributing

## Slice 07.2 publication review

Use the [publication readiness record](docs/13-development/slice-07-2-publication-readiness.md)
and its exact file allowlist for independent review. Preserve the original live
reports and consumption markers. Publication and each Git mutation require
separate authorization.

## Slice 04 Membership/RBAC

Reuse the Slice 03 dependency lock; no additional package is needed. After verified
disposable Slice 03 setup, run `python scripts/provision_slice04.py --confirm-disposable`
then `python scripts/run_slice04_tests.py --suite all --postgresql --output docs/slice-04-all-results.json`
using the isolated interpreter. Access tests reset only new Membership/Governance/test-audit
tables; never run against useful authorization data. See [report](docs/13-development/phase-01-slice-04-report.md).

## Slice 03 identity validation

Install candidate dependencies with `python -m pip install --require-hashes -r tooling/requirements-slice-03.lock`
and the editable distribution with `python -m pip install --no-build-isolation --no-deps -e .`
using the isolated interpreter. See [Identity test setup](docs/08-security/isolated-identity-slice03.md).
`scripts/validate_slice03.py --postgresql` writes only Slice 03 evidence. Identity integration
tests explicitly reset the disposable database's identity/test-support tables, never tenant
records; do not run them against useful identity data. Real OIDC/production bootstrap remain disabled.

## Isolated Slice 01 development

For Slice 02, install the full candidate graph with
`python -m pip install --require-hashes -r tooling/requirements-slice-02.lock`, followed
by `python -m pip install --no-build-isolation --no-deps -e .` using the isolated interpreter.
Offline checks: `python scripts/validate_slice02.py`. This writes separate Slice 02
results, never historical reports. Database tests are a separate explicit opt-in:
[disposable PostgreSQL instructions](infrastructure/database/testing/README.md).
Fresh Windows 3.12.10 hash-verified install was executed; POSIX and PostgreSQL test
execution remain unverified. Production dependency approval remains blocked.

Python 3.12 is the candidate development range; 3.12.10 on Windows x64 was tested.
This is not production runtime approval. Use the existing validation environment or create
one with `python -m venv .venv-validation`, then run from the repository root:

```powershell
.\.venv-validation\Scripts\python.exe -m pip install -r tooling/requirements-slice-01.txt
.\.venv-validation\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
.\.venv-validation\Scripts\python.exe -m pip check
.\.venv-validation\Scripts\python.exe scripts/run_slice_tests.py --suite all
.\.venv-validation\Scripts\python.exe scripts/check_import_boundaries.py
.\.venv-validation\Scripts\python.exe -m ruff check .
.\.venv-validation\Scripts\python.exe -m ruff format --check .
.\.venv-validation\Scripts\python.exe -m mypy
.\.venv-validation\Scripts\python.exe scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/slice-01-final-validation.json
```

On Linux/macOS replace the interpreter with `.venv-validation/bin/python`; those platforms
have not been executed for this slice. Separate suites use `--suite unit`, `architecture`,
`parity` or `contract` and a distinct `--output docs/slice-01-<layer>-results.json`.
Formatting changes use `-m ruff format .`. Ruff intentionally covers slice Python files,
not historical tooling. Mypy strictly checks source and the import checker, not tests.

One development-only setuptools distribution exposes the three existing source roots;
it has no runtime dependency declarations. Exact pins cover the development dependency
graph, with registry metadata/artifact hashes and the pip acquisition report retained.
This is not an offline/hash-enforced lock or a verified clean-machine install: index
availability and platform artifacts remain external inputs. Legal/security/compatibility
approval under VAL-001/002 remains open. `tzdata` supplies IANA data on Windows, not a
domain library dependency. unittest is retained; no frontend tools are installed.
Node/TypeScript version selection remains deferred until an authorized frontend task.
See the [Slice 01 report](docs/13-development/phase-01-slice-01-report.md).

Read [AGENTS.md](AGENTS.md) and the owning context specification before changing files. Foundation review is the gate before implementation. Propose changes with requirement IDs, affected contracts, threat analysis, tests and acceptance evidence. Do not introduce production dependencies until the relevant validation register item is resolved.

Use Python 3.12 for the standalone foundation tooling (local interpreter used during initialization; not a confirmed product runtime matrix). Optional validator setup, for a developer to execute after approving dependency acquisition:

```powershell
python -m venv .venv-validation
.\.venv-validation\Scripts\python.exe -m pip install -r tooling/requirements-validation.txt
.\.venv-validation\Scripts\python.exe -m pip check
.\.venv-validation\Scripts\python.exe -m unittest discover -s tests/contract -p "test_*.py" -v
.\.venv-validation\Scripts\python.exe scripts/validate_foundation.py --require-jsonschema --require-openapi
```

Run the validator, review changed Markdown, inspect proposed schema evolution and add positive/negative fixtures. Record actual results, never presumed passes. Do not run commit or push on the user's behalf. Images under `resources/` must remain unchanged and must not be published without review.

Dependency versions for production will be pinned with provenance, hashes and license/SBOM review after compatibility PoCs. The validation-only requirements file is not a production dependency lock.

## Portable validation environment and evidence

On POSIX use `python3 -m venv .venv-validation` and replace the executable above with `.venv-validation/bin/python`. No activation or machine-specific temporary import path is required. The development requirements file pins the actual resolved validator dependency graph; artifact hash/offline/legal review is a separate release gate. Only schema/YAML/OpenAPI tooling is installed, not the product stack. Python 3.12 on Windows x64 is the actual tested validator environment, not claimed cross-platform product support.

The validator now writes `docs/hardening-validation-results.json` by default and rejects writing over historical `docs/validation-results.json`. `--output` can select another non-historical repository report path. Preserve the initial report and command records; Phase 0.1 baseline and new results are distinct. See [hardening report](docs/13-development/architecture-hardening-report.md), [schema inventory](docs/06-contracts/schema-inventory.md) and [readiness gates](docs/13-development/readiness-gates.md). Never use the one-shot initializer to regenerate manually refined documentation.
