# ACC-01-IAM-P01-H06 — source investigation and guarded attribution

Status: **IN_PROGRESS — SOURCE_DEFECTS_IDENTIFIED; FAILED_STATEMENT_ATTRIBUTION_PENDING**.
This is not `ACC-01-IAM-P01-H06_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION`.
The H05 candidate manifest, accepted ORG manifests, all migration sources and
the failed deployment are preserved unchanged. Gate A BLOCKED; Production DISABLED.

## Authority and ownership

IAM-P01-OWNER-AUTH-001; VAL-AD-001; validation-infrastructure adapter scope only.
Identity owns principals/credentials, Governance owns enrollment, and canonical
Audit owns the enrollment event. No domain/port/contract/product extension or
permission/RLS exception is authorized by this investigation. Owner exclusively
executes tests, validators, Docker, SQL, installation, recovery and Git writes.

Owner evidence: H05 SourceIntegrity, Preservation, Application and eight static
Preflight checks passed. The failed run is
`nexus-val-65c925595cbb4ed9a0cc12e384aa9edf`; port 32770; persisted state
`VALIDATION_TARGET_ATTESTED`; cluster recorded; schemaInstalled false.
Attestation/fixtures/Audit-review/sealed/preparation-diagnostics artifacts absent.
Owner observed one syntax error with position 32071, token redacted; exact
statement correlation returned `[]`. No subsequent runtime state is assumed.

## All four position candidates

Read complete contents of the four files, their execution paths, and ACC-01
001–006. Locations below use universal newlines and a one-based character offset,
not byte offsets. The source at/before these locations is ASCII.

| SQL file | Revision | Line:column at 32071 | Source finding |
|---|---|---|---|
| `infrastructure/database/migrations/versions/fp005_007_management_execution.sql` | fp005_007 | 548:37 | Inside `USING(organization_id)` in a JOIN; valid SQL construct |
| `infrastructure/database/migrations/versions/fp005_008_platform_audit_capacity.sql` | fp005_008 | 589:27 | Inside the role-name comparison in a parenthesized subquery; valid construct |
| `deployments/local/acc01/migrations/acc01_003_organization_hierarchy.sql` | acc01_003 | 591:4 | `AND` in a parenthesized aggregate Boolean expression; valid construct |
| `deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql` | acc01_006 | 514:24 | Space immediately after `NULL`, before the first unparenthesized CASE `THEN` |

Confirmed source defect in 006 lines 513–520:
`IF ... IS DISTINCT FROM CASE WHEN ... THEN ... END ... THEN` exposes the
CASE's first THEN at parenthesis depth zero to the PL/pgSQL IF expression reader.
This is not a missing semicolon, percent placeholder or dollar-quote mismatch.
Both CASE expressions in this IF need an unambiguous expression boundary.

Checked the actual PostgreSQL **REL_17_7** grammar source:
<https://github.com/postgres/postgres/blob/REL_17_7/src/pl/plpgsql/src/pl_gram.y>.
`expr_until_then` calls `read_sql_expression(K_THEN, "THEN")`.
`read_sql_construct` stops on that token at parenthesis depth zero, tracks
parentheses/brackets (not CASE depth), and strips whitespace after the last
accepted token. It consequently presents an incomplete CASE expression ending
in `NULL` to the SQL parser. Its end-of-input position is consistent with the
observed 32071. This confirms a source/parser defect and provides strong
position-based attribution, **not an exact match to the unavailable failing
statement**. No PostgreSQL parser or installation was executed by the assistant.

The other three files' complete textual review found no corresponding syntax
defect at the reported position. This is not a PostgreSQL syntax-validation pass.
Their frozen bytes must not be changed to address the 006 finding.

## Execution and offset semantics

- `_upgrade_base` uses the real Alembic wrappers through successive heads
  s03_001, s04_003, s041_003, s051_001, s072_001. No offline renderer,
  statement splitter or body concatenator is used.
- `_install_schema` executes each historical FP005 SQL source separately in
  inventory order, then each ACC-01 001–006 source separately. The ledger moves
  after each revision; 001 and 002 share the transition from fp005_008 to
  acc01_002. 003 expects 002, 004 expects 003, 005 expects 004, 006 expects 005.
- `Path.read_text("utf-8")` uses universal newline conversion. Disk byte hashes
  and PostgreSQL character positions are different measurements.
- The engine's raw-SQL hook doubles percent signs for psycopg's parameter
  processing; it is intended to deliver original literal percent signs to the
  server. Do not compare the driver's escaped intermediate representation to
  server SQL, or blindly replace `%` in server evidence. Doubled-percent
  mismatches must be reported, not accepted as exact evidence.
- The four candidate file calls have no value bindings. Credential ALTER ROLE
  statements use psycopg Identifier/Literal composition separately. Fixture
  inserts and enrollment use SQLAlchemy bound values separately. Their values
  must never appear in diagnostics.
- Dollar-quoted PL/pgSQL bodies contain embedded SQL and semicolons; splitting
  batches on semicolons or collapsing literal/body whitespace is unsound.
- Generated marker, role, grant, ledger, attestation and fixture statements are
  separate short statements, not an assembled 32071-character installer batch.
  An error's external statement position must not be confused with an internal
  function-query position.

## Remaining Prepare chain review

| Phase | Existing semantics and findings |
|---|---|
| Resources/target | create/bind, persist CREATED, observe live database/user/version/cluster/marker, persist ATTESTED. Owner evidence proves the latter checkpoint, not schema installation. |
| Fresh installer | Separate `engine.begin()` owns schema transaction; fresh schemas/roles/marker guards; original source hashes; role envelopes; no historical wrapper changes. The outer attestation connection stays open unnecessarily during installation; it is not the schema transaction owner. |
| Migrations/postconditions | Historical inventory then 001–006; attestation schema and eleven postcondition predicates in the same schema transaction. ACC-01 ledger UPDATEs do not independently assert affected row counts. No schema commit checkpoint is persisted immediately after `engine.begin()` exits. |
| Verification | Fresh connection checks revision, Docker re-verification, `reattest()` checks exact installation task/cluster and revision. Exceptions here leave the same ownership checkpoint as installer failure. |
| Fixtures | Two human principals and the actor's Argon2 verifier are inserted in one later transaction. Column names match s03_001 and regional defaults in 006. Operator is a distinct subject using the dedicated DB operator login, not an implicitly authenticated actor. No verifier/password is evidence. Missing fixtures.json does not prove fixture transaction rollback. |
| Enrollment | Dedicated operator connection; explicit SERIALIZABLE root; six bound arguments match the SQL signature. Authority insertion and canonical Audit append share the root transaction. Python precomputes the digest without reading a prior head; valid only for the expected empty fresh platform history. Do not assume a nonempty head is supported. |
| Publication | fixtures.json and attestation.json are separate atomic file replacements after committed enrollment. `schemaInstalled=true` and final state are written only afterward. These files are not transactional with PostgreSQL. There are no durable schema/fixture/enrollment commit checkpoints. |
| Audit readiness | Confirmed downstream defect: AuditReview and restart pass an existing SQLAlchemy TextClause to `text(statement)`. Also they call Identity-only history functions through nexus_validation_owner; the SQL checks session_user=eaag_s03_identity. Do not relax those checks; future correction must use the existing authenticated Identity capability. |
| Runtime readiness | No actual application start, protected role-envelope readiness, canonical history verification or browser result follows from static preparation checks. Keep separate from installation success. |

## Additional confirmed source defects / security-review hold

1. The installer diagnostic callback is discarded at owner.py line 162. The
   final exception reports a third-party cursor frame rather than the owning
   repository operation. Persistent preparation diagnostics remain unimplemented
   in this investigation checkpoint; do not claim otherwise.
2. 006's `governance.iam_p01_execute` declares `display_name` and uses
   `display_name=display_name` in SELECT/UPDATE (lines 1053–1058). This is
   ambiguous under default PL/pgSQL variable-conflict rules; choosing variable
   or column globally would silently change semantics. It needs distinct local
   names and qualified table references, not a conflict-rule override.
3. 006's workspace-effective CTE starts only when the selected workspace is a
   root and then traverses children. Thus a selected non-root workspace cannot
   become eligible. The existing owning ancestor-eligibility port must be
   considered; no permissive shortcut is authorized.
4. **Material capability/RLS conflict requiring reviewed resolution**: new
   SECURITY DEFINER roots owned by eaag_s02_owner directly inspect/mutate
   organization tables with FORCE ROW LEVEL SECURITY. Historical policies
   grant scoped access to specific runtime/capability owners, not automatic
   access to the table owner. NOINHERIT/non-superuser ownership does not bypass
   FORCE RLS. A broad owner policy, runtime grant, BYPASSRLS or disabled FORCE
   RLS is not an acceptable incidental fix. Review the owning participant
   composition and denied/cross-tenant coverage before final H06 delivery.

Potential additional lazy-planning issues (for example fields of an unassigned
record in a platform-only branch) remain hypotheses, not confirmed runtime
failures. Source review is not exhaustive semantic verification by PostgreSQL.

## Why the previous correlation returned no explanation

Confirmed diagnostic defect: `except Exception: output=[]` erased import,
ownership, Docker, source and parse failures. `[]` proved none of them passed.
It also omitted apps/control-plane/src from its explicit import bootstrap.

Other possibilities were not established: nondefault PostgreSQL log headers,
no backend PID, JSON logging, missing/non-tab multiline continuations,
tail truncation, log rotation, omitted STATEMENT logging, percent transformations,
terminal newline differences, source drift, or an internal rather than external
cursor position. The previous regex recognized only one header shape; dropped
non-tab continuation lines silently; and could associate across stream boundaries
or recognize SQL content containing `ERROR:` as a log header. No one of these
is claimed as the actual cause of this Owner result.

## Consolidated diagnostic and regression sources

`scripts/iam_p01_prepare_diagnostic.py`:

- Import-safe, exact failed-run ID/database/port/state; rejects symlinks/junctions.
- Explicit imports/ownership/Docker/source-pin/log-read/parsing/association/
  correlation/live-snapshot stage results. No empty-array-as-result behavior.
- Existing verify_all resource IDs/labels/image/network/volume/loopback checks
  precede log or SQL access. No candidate adoption, installation retry or cleanup.
- Reads only existing logs (tail 20000; capture rejected above 8 MiB; 30s timeout).
  The byte check is after subprocess capture, not a transport memory-bound claim.
- Default/nondefault textual prefix and JSON log support; same-backend,
  same-stream error association; exact whole-file equality only. Does not
  collapse meaningful whitespace, guess truncated SQL or accept percent edits.
- Read-only PostgreSQL transaction, target identity/cluster recheck before
  catalog inspection, 10s statement/2s lock timeouts, rollback/dispose.
- Schema/table/function presence, bounded ledger/checkpoint rows, fixture/
  credential/enrollment/Audit-event existence only. No raw verifiers, statement
  bodies, log lines, passwords, connection strings or exception messages.
- Reports committed-phase classification, never calls that exact failing-
  operation attribution; Audit-event presence is not chain verification.

`tests/identity/test_iam_p01_prepare_diagnostic.py` covers parser/association
failures, literal whitespace, JSON, real four source candidates and the real
006 offset, truncation/percent mismatch, secret exclusion, explicit import
failure and partial preparation phase classification. Authored, NOT EXECUTED.
These are not full installer, cleanup or PostgreSQL syntax regression tests.

## Cleanup compatibility review (no execution authorized now)

- ATTESTED with installer rollback: cleanup rechecks live database/owner/version/
  cluster, permits absent marker, and retains exact Docker ownership requirements.
- Installed but no fixtures, fixtures committed but no enrollment, enrollment
  committed but no artifacts: cleanup does not require fixtures.json; it checks
  marker and matching installation identity if installed.
- Cluster/marker/resource mismatch: fail closed; no disposal.
- Crash before resource IDs are persisted: verify_all rejects unbound resources;
  this is a cleanup/recovery hold, not permission to guess IDs or remove resources.
- Existing cleanup journal/proof logic remains unchanged. This source review and
  phase-classification tests do not establish successful cleanup execution.

## Single guarded Owner procedure

Preserve the current run. Do not run Prepare, Cleanup, migrations, runtime start
or provisioning. Use the existing environment; do not install dependencies.

```powershell
Set-Location 'E:\Enterprise AI Gateway'
& .\.venv-fp005\Scripts\python.exe -B .\scripts\iam_p01_prepare_diagnostic.py `
  --owner-run `
  --directory 'C:\OwnerProtected\IAM-P01-Isolated-b8fb09a79f1249c2a5154296f447b18e\nexus-val-65c925595cbb4ed9a0cc12e384aa9edf'
```

Nonzero exit means blocked/unattributed; JSON identifies the failed stage.
Return only that sanitized JSON, never raw logs. Optional Owner offline
regressions (not required to collect the diagnostic):

```powershell
& .\.venv-fp005\Scripts\python.exe -B -m unittest discover `
  -s tests/identity -p test_iam_p01_prepare_diagnostic.py -v
```

## Delivery limitation and inventory

H06 is not source-complete: persistent Prepare diagnostics/checkpoints, reviewed
corrections, full regression coverage and final candidate rebinding remain.
The accepted H05 manifest is deliberately NOT regenerated or relabeled while
its SQL is being correlated. `docs/acc01-iam-p01-h06-investigation-delta.json`
inventories only this additive investigation checkpoint. It does not authorize
execution or replace the authoritative H05 runtime candidate.

Assistant performed source reads, source-only offset inspection and a read-only
fetch of the PostgreSQL 17.7 grammar. An initial PowerShell source-inspection
expression had a parser error and was corrected. No tests, builds, validators,
Docker/SQL/runtime/recovery operations, dependency installs or Git writes ran.
