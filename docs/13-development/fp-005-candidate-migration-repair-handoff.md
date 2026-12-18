# FP005 unpublished migration repair — source prepared, Owner execution gate

Status: baseline repairs applied; superseded by [management execution handoff](fp-005-s06-management-execution-handoff.md) for fp005_007 Owner execution.
Baseline repairs are Owner-confirmed applied (fp005_004 and fp005_005 create,
ledger advanced to fp005_005). fp005_006 capability source is now prepared and
awaiting Owner Stage A advance + CAP validation. No new execution occurred.

## Repair 1 — fp005_004 workspace_id alias

Repository evidence establishes fp005_004 as an unpublished development candidate:
untracked by `git ls-files`, absent from `git log --all -- path`, listed as `??`
proposed candidate; S04 explicitly offline-only, production disabled; actual lab
evidence records failed CREATE and rollback to fp005_003. No released/published/
production baseline is evidenced by repository/Owner records. This is not an
assertion that an external deployment audit was performed.

Owner explicitly authorizes this repair conditional on that classification.
`docs/migration-repairs/fp005_004/` retains original SQL/wrapper bytes, exact diff,
starting manifest and machine-readable repair classification/rationale.

SQL change only:

```diff
- SELECT m.organization_id,NULL::varchar
+ SELECT m.organization_id,NULL::varchar AS workspace_id
```

The first UNION arm now names the same workspace column returned by the second
arm and RETURNS TABLE; no values, filters, scope/Policy/privileges or topology
change. Hash guard in fp005_004_management_context.py is updated accordingly.
No stamp, function-body validation disable or unrelated SQL repair.

Before SQL SHA256:
`f6f50faede1b9f913081e86964fbe88c9b1558870f3191be9affcec4d2c1ab23`.
After:
`18441c382a00b9e3f99735984adbcdf48913699d3736bf299af9beb39f6f1fbb`.

## Repair 2 — fp005_005 CASE parenthesization (H02-R02)

Owner Stage A reached fp005_005 and reported SQLSTATE 42601
`syntax error at end of input` at reported character 1856 in
`audit.fp005_append_management`. Two PL/pgSQL IF conditions embed an
unparenthesized CASE expression; the likely cause is the PL/pgSQL IF expression
reader terminating at the second CASE's `THEN`. Exact repair is parenthesization
only, preserving every predicate.

```diff
-  CASE WHEN p_resolution='unresolved' THEN 'authentication' ELSE 'authorization-denied' END
+  (CASE WHEN p_resolution='unresolved' THEN 'authentication' ELSE 'authorization-denied' END)
@@
-  CASE WHEN p_action='identity.http.denial' THEN 'authentication'
+  (CASE WHEN p_action='identity.http.denial' THEN 'authentication'
        WHEN p_action LIKE 'organization.%' THEN 'organization-change'
-       ELSE 'workspace-change' END THEN
+       ELSE 'workspace-change' END) THEN
```

No predicate, isolation, privilege, resource, digest, canonical chain or graph
change. Before SQL SHA256
`1cf62e89a37e46ea792fb7c518ece5b0ff9d61c75d117a14faaeee7bbe8dfb1f`, after
`9d54c7afd67552fa8c8bbe48f874e123737bc21e1ff73aa9c0b8f53803efbfa2`.
Wrapper hash guard updated accordingly. `docs/migration-repairs/fp005_005/`
retains original bytes, exact diff, starting manifest, the Owner failure summary
and machine-readable repair record. Confidence is source-level high; the agent
did NOT compile or execute the repaired SQL. The supplied summary did not
distinguish statement_position from internal_position, so the exact outer
statement mapping remains a documented hypothesis; the new diagnostics below
capture both so the next Owner run resolves it definitively.

Static review of remaining fp005_002..005 SQL: the only other CASE site is a
SQL-language SELECT expression in fp005_004 (line 52), not a PL/pgSQL IF
condition; no additional confirmed creation defect. fp005_004 alias repair is
preserved unchanged.

## Migration diagnostics (H02-R02)

`scripts/fp005_migration_diagnostics.py` captures only sanitized facts and never
exports DSN, credentials, tokens, parameter values or arbitrary SQL. It emits:
failed revision, exact migration source path, source SQL SHA256, SQLSTATE,
primary/detail/hint/context (only when the failing statement is an exact
version-controlled migration SQL body or its lab percent-escaped equivalent),
statement_position and internal_position (kept distinct), a statement_position
source line/column/excerpt, an internal_query excerpt clearly labelled NOT outer,
and an explicit "no SQL parameter values included" marker. Arbitrary provisioning
SQL and raw exceptions are withheld. `fp005_development_lab.advance` now requires
an explicit expected ledger, records before/after ledger and cluster, verifies
rollback on the same cluster, and raises a structured
MigrationExecutionFailure. Stage A/C report distinct statuses: migration execution
failure, prerequisite-blocked (exit 2), and general failure — never an
unexplained AssertionError for a missing Stage A.

## Validation gate / S06 continuation

Owner-reported baseline closure: Stage A PASS, fp005_004 and fp005_005 created,
ledger advanced fp005_003 → fp005_005 on cluster 7720300443366457382; 45 repair/
source/wrapper tests, 857 offline regression (19 opt-in skips), 19 actual lab
tests; Stage C blocked ONLY on nine Ruff findings (now source-fixed). Fresh
reconstruction was not executed. These remain Owner-reported evidence, not new
agent execution; overlapping counts are not inflated.

fp005_006 capability source is now prepared (approval record/issuer/consumer,
readiness predicate, coordinated audit isolation, guard refinement, bounded
roles). Actual fp005_006 creation, capability and CAP tests remain Owner work.
The existing lab is at fp005_005 and must NOT be reset; Stage A advances it to
fp005_006 transactionally. A further creation failure is not authorization for
additional SQL edits.

Remaining source limitations: managed lifecycle remains authoritative-only
(undefined coordinated transitions still reject); the full SEC-01 end-to-end
coordinated workflow and CAP-01..20 are prepared as tests but not executed.

## Owner PowerShell — only two mandatory commands

Run from the actual repository with its existing pinned virtual environment:

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$env:PYTHONDONTWRITEBYTECODE='1'
& .\.venv-fp005\Scripts\python.exe -B .\scripts\fp005_owner_validation.py --stage A
if ($LASTEXITCODE -ne 0) { throw 'Stage A failed: return evidence; do not reset or continue.' }
& .\.venv-fp005\Scripts\python.exe -B .\scripts\fp005_owner_validation.py --stage C
if ($LASTEXITCODE -ne 0) { throw 'Stage C failed: return evidence; no acceptance.' }
```

No separate package installation/environment bootstrap is required: child commands
receive explicit PYTHONPATH, no plugin autoload/cache, and historical live opt-ins
stay disabled. Scripts themselves are newly prepared and not executed by agent.

If the lab is left at a partial ledger (fp005_004 or fp005_005), run Stage A with
an explicit expected ledger so the tool resumes that exact checkpoint instead of
stopping on an unexpected state:

```powershell
& .\.venv-fp005\Scripts\python.exe -B .\scripts\fp005_owner_validation.py --stage A --expected-ledger fp005_005
```

The same `--expected-ledger` is accepted for fp005_003, fp005_004, fp005_005 and
fp005_006. An unrecognized ledger stops with
`UNEXPECTED_LEDGER_EXPLICIT_REVIEW_REQUIRED`. Normal Stage A does NOT reset.

### Stage A expected / stop

- Read-only current manifest/detached hash/all bindings/index check.
- Verify Docker task ownership/loopback/mount/image, database marker/version/
  session and expected cluster before SQL. No new target implicitly selected.
- Ledger must be fp005_003/004/005 (resume) or fp005_006 (already applied);
  any other state/cluster/source mismatch stops.
- Provision development-only operator/management credentials and actually run
  fp005_006 transactionally via lab `advance --expected-ledger <ledger>`.
- Run repair/capability/graph source tests and actual baseline + CAP tests.
- Expected exit 0, status OWNER_STAGE_A_PASSED, ledger fp005_006.
- On SQL error/privilege/signature/test mismatch exit 1, return JSON. A later
  creation failure is not authorization for additional SQL edits.

### Clean-install reconstruction — optional separate destructive consent

After returning the first Stage A/C evidence, the Owner may explicitly request
the tool's guarded reconstruction of ONLY the verified disposable lab:

```powershell
& .\.venv-fp005\Scripts\python.exe -B .\scripts\fp005_owner_validation.py --stage A --reconstruct --confirm RECONSTRUCT-OWNED-ENG-LAB-001
if ($LASTEXITCODE -ne 0) { throw 'Reconstruction stopped: return evidence; do not reset again.' }
& .\.venv-fp005\Scripts\python.exe -B .\scripts\fp005_owner_validation.py --stage C
```

This option destroys that exact lab's synthetic data and private credentials,
then creates fresh owned resources and replays migrations; it is NOT automatically
executed by normal validation or the agent. It verifies source/cluster/ledger
and Docker ownership before deletion. Retained/unidentified/production resources
are forbidden. Preserve diagnosis evidence first. The same source graph has
two heads, but only FP005 lineage is executed on its marker; FP004 wrappers are
not falsely run on an incompatible target.

### Stage C expected / stop

Requires Stage A PASS for the exact same candidate hash. If Stage A evidence is
missing or mismatched, Stage C exits 2 with OWNER_STAGE_PREREQUISITE_BLOCKED
and reports testsExecuted=false, rather than an unexplained failure. Otherwise
it runs complete prior offline regression + new repair/diagnostic tests, actual
lab suite, Ruff candidate Python, architecture, Foundation JSON Schema/OpenAPI,
pip check, graph and integrity. Expected 0 FAIL, no new skip/xfail; original 19
PostgreSQL opt-in skips remain. Counts must be taken from actual Owner output,
not this source handoff. Stage C status is NOT S06 implementation acceptance.

### Stage B — deliberately unavailable

`--stage B` returns exit 3 / NOT_READY_H02_S06_SOURCE_INCOMPLETE, not a fake
integration PASS. Do not run it as a completion check yet. CAP-01..20, management/
approval/RLS/lifecycle/concurrency/recovery tests require remaining source.

## Return these evidence files

External local output avoids self-binding cycles and historical repo overwrite:
`$env:LOCALAPPDATA\Temp\opencode\fp005-owner-repair-evidence\`.

- `stage-a-results.json`
- `stage-c-results.json`
- `foundation-results.json`
- any archived `stage-*-results-*.json` from unsuccessful/repeated runs

Files contain exact child commands/stdout/stderr/exit codes, candidate and cluster
identity; no credential state file should be sent. Never return private lab.json
or container environment. Agent will append reviewed Owner evidence later.

Gate A BLOCKED; Production DISABLED; S07/S08/FP006 NOT_STARTED. No staging,
commit/push, tests, Docker/DB connections, migration or builds executed by agent.
