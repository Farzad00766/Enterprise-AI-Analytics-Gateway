# Slice 04.1 user execution handoff

New PostgreSQL migrations/tests are **not executed by the coding agent** after the user's
handoff instruction. Do not treat source/static checks as database security evidence.
Run only against the existing verified disposable synthetic environment, never useful data.
Tests reset named Identity/Membership/Governance fixture tables. Close other test processes.

## Docker and migration (PowerShell, repository root)

```powershell
Start-Process 'C:\Program Files\Docker\Docker\Docker Desktop.exe'
# Wait until Docker Desktop reports ready.
docker compose -f infrastructure/database/testing/compose.yaml up -d --wait
.\.venv-validation\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
.\.venv-validation\Scripts\python.exe scripts/provision_slice041.py --confirm-disposable
if ($LASTEXITCODE -ne 0) { throw 'Stop: provisioning failed; do not run tests' }
.\.venv-validation\Scripts\python.exe scripts/provision_slice041.py --confirm-disposable
if ($LASTEXITCODE -ne 0) { throw 'Stop: repeat provisioning failed' }
.\.venv-validation\Scripts\python.exe scripts/run_slice041_tests.py --suite postgresql --postgresql --output docs/slice-04-1-postgresql-results.json
if ($LASTEXITCODE -ne 0) { throw 'Stop: new PostgreSQL validation failed' }
.\.venv-validation\Scripts\python.exe scripts/run_slice041_tests.py --suite all --postgresql --output docs/slice-04-1-all-results.json
if ($LASTEXITCODE -ne 0) { throw 'Stop: combined validation failed' }
.\.venv-validation\Scripts\python.exe scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/slice-04-1-user-foundation.json
```

Requires existing head s04_003 and retained `.slice02-test/connections.json`; no need to
rerun older provisioning scripts that broadly grant functions or overwrite old evidence.
If the database/roles are absent, STOP and request controlled fixture recovery; do not
delete local configuration, reset a volume or rerun initialization blindly.
New head should be s041_002. Provisioning compares before/after owned data using the
offline fixture administrator to avoid RLS-hidden preservation checks; it exports counts
and a preservation boolean, never rows/verifiers/fingerprints/connection strings.
Runtime privilege tests use actual restricted logins, never that administrator.

Send the new results JSON files back for review. No successful count is assumed in advance.
Failure traces should remain sanitized; never share `.slice02-test` or credentials.

## Commit and push — user only, after review and passing database validation

The working tree includes earlier uncommitted slices. Review the intended scope before
staging; the following is not a request to discard or automatically include prior work.

```powershell
git status --short
git diff --stat
git diff --check
# Explicitly stage only reviewed paths (replace the examples with your chosen scope).
# git add -- <reviewed-path-1> <reviewed-path-2>
git diff --cached --stat
git diff --cached --check
# Only after reviewing staged content and all validation results:
git commit -m "Add isolated cross-context transaction coordination foundation"
git push origin main
```

No stage/commit/push has been performed by the coding agent. Production/runtime/security
gates remain disabled even after a successful test run or commit.
