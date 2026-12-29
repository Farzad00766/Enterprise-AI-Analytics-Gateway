# IAM-P01-H08/009 — confirmed RCA and source remediation

Status: **IAM-P01-H08-009_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Gate A **BLOCKED**. Production **DISABLED**. Engineering **NOT ACCEPTED**.
All conclusions below distinguish source proof, Owner evidence and unexecuted tests.

## 1. Owner evidence and preservation

The failed candidate SHA-256 is
`aa905540b187f3303ef8a5b6aa3489af5160097cc3706f0fba6aab168ffc4a63`.
Its exact manifest is archived as `docs/acc01-iam-p01-h08-008-source-delta.json`.
Its original verifier is preserved under
`docs/source-snapshots/iam-p01-h08-008/packages/persistence/src/eaag_persistence/iam_authorization_envelope.py`,
SHA-256 `c0a45d38349196ed18eb3db2c896b3b78f482b034b634a3d42b23d18d4c27411`.

Only these necessary, non-secret evidence files were read:

- `C:\OwnerProtected\IAM-P01-H08-008-df5e5b96788b4869a9b8b86630fbf525\nexus-val-65c4eb20cff94f86a7beacccc43d0678\preparation-diagnostics.json`
- `C:\Users\user\AppData\Local\Temp\opencode\iam-p01-h08-cycle-a7fbae8160074af5b7ea60c93cc11c0a\report.json`

They show resource binding and successful target attestation, followed by
`migration-acc01-008`, `AuthorizationDenied`, SQLSTATE null, schema rolled back,
Production false. The preparation record identifies backend PID 78, Python
operation source `scripts/acc01_migrate.py:324` and exception source
`packages/persistence/src/eaag_persistence/iam_authorization_envelope.py:103`
in that candidate. There is no committed schema checkpoint or enrollment.
The cycle records successful eight source gates, AuthorizationContracts and
Preflight, then Prepare exit code 1. Its null `runDirectory` does not mean no
resources were created: capture in the wrapper occurs only after Prepare succeeds.

No credential file, ownership file, database or container in the retained run was
read. Neither evidence file nor either protected directory was copied, edited,
retried, recovered or cleaned up. The new source denylist includes the failed run.
Earlier H05–H08 archives and diagnostic V1/V2 remain unchanged.

## 2. Originating defect — confirmed from source

Requirement ID for this remediation: **H08-009-RCA-001**.
The owning boundary is the persistence adapter's read-only authorization-readiness
contract, not a new domain aggregate or application capability. Audit continues
to own the fence/block state; the installer owns its transaction.

The exception's immediate condition is `ready is not True` after the one aggregate
catalog SELECT. This is a Python `AuthorizationDenied`, not a PostgreSQL permission
exception. That explains a null SQLSTATE and empty denied-object/function context.

The originating defect is in the two policy-expression comparison constants,
at original verifier lines 27 and 37. Both use:

```text
organization_id=nullifcurrent_setting'eaag.organization_id',true,''
```

But PostgreSQL 17.7 deparses `NullIfExpr` with uppercase `NULLIF`:

```text
((organization_id)::text = NULLIF(current_setting('eaag.organization_id'::text, true), ''::text))
```

The query's `regexp_replace(...,'[[:space:]()]|::text','','g')` removes formatting
and text casts, but does not change case. Its result is:

```text
organization_id=NULLIFcurrent_setting'eaag.organization_id',true,''
```

The SQL `=` string comparison is case-sensitive for this controlled profile.
Therefore both intended policy comparisons are false, even when DDL, role,
ACL and RLS prerequisites are correct. A false conjunct is enough to reject
the complete aggregate. NULLIF is special SQL syntax, not a lowercased ordinary
function name. Source spelling `nullif` in CREATE POLICY is not its catalog spelling.

Independent source evidence:

- PostgreSQL tag **REL_17_7**, `src/backend/utils/adt/ruleutils.c`,
  `get_rule_expr`, `case T_NullIfExpr`, lines 9111–9119:
  `appendStringInfoString(buf, "NULLIF(")`.
  [Upstream pinned-release source](https://github.com/postgres/postgres/blob/REL_17_7/src/backend/utils/adt/ruleutils.c#L9111-L9119).
  This source was read over HTTPS; no PostgreSQL program was executed or installed.
- `infrastructure/database/migrations/versions/s064_001_audit_integrity.sql:24-25`
  defines `integrity_block_read` using the intended expression.
- `deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql:35-38`
  defines fence USING and WITH CHECK with the same expression.
- Existing repository fixtures in `tests/identity/test_iam_p01_h08.py` and
  `tests/identity/test_iam_p01_h08_inspect.py` already represent catalog output
  with uppercase `NULLIF`; they exercised the separate diagnostic parser.

**Attribution limit:** historical diagnostics contain only the aggregate outcome,
not individual catalog values. The representation mismatch is a deterministic
source defect sufficient to explain the failure. No claim is made that every
other predicate was true, or that a per-predicate live catalog dump was collected.

## 3. Complete relevant caller chain and authorization context

Fresh preparation:

1. Owner `scripts/iam-p01-h08-owner.ps1` runs source gates, Preflight and Prepare
   through `scripts/iam-p01-isolated-owner.ps1`.
2. The isolated wrapper dispatches `iam_p01_isolated_owner.py --action prepare`.
3. `IsolatedRun.prepare()` checks state/image/current candidate and creates the
   preparation trace; `_prepare()` binds new resources and attests the target.
4. `_prepare()` opens `PreparationTrace.transaction(engine, "schema")`.
   The owning engine authenticates as `nexus_validation_owner` on the exact
   new numeric-loopback task-owned database. Credential contents are not needed
   for this investigation and were not read.
5. `_install_schema(connection, ...)` reuses that physical connection. Historical
   wrappers use the established local role transitions and RESET ROLE.
   The canonical owning installer then executes migrations 001–007 and verifies
   the 007 predecessor.
6. At `diagnostic("migration-acc01-008")`, it verifies historical participant
   bodies/metadata, executes the pinned 008 SQL, and advances the one ledger row
   007→008 on the **same uncommitted connection**.
7. `_install_schema()` calls `verify_iam_authorization_envelope(connection)`.
   This is a catalog SELECT under the existing installer context, not a call
   into the private SECURITY DEFINER append/fence functions.
8. The two incorrect expression reference strings make intended catalog state
   fail readiness. The verifier raises `AuthorizationDenied`.
9. `PreparationTrace.transaction()` catches and rolls back, records
   `transactions.schema="rolled-back"`, then rethrows. `prepare()` records the
   sanitized failure. Commit, installation-attestation creation, fixture creation,
   enrollment and runtime stages are not reached.

The envelope is expected **after 008 DDL and ledger advance, before commit**.
It is a computed predicate over catalogs, not a separately initialized object,
service, configuration row or bootstrap registration.

The `acc01_target.installation` schema/function is created later in a fresh
install. The envelope does not reference it. No circular initialization dependency
exists in this relevant path; creating attestation earlier or committing DDL before
verification would not correct the string mismatch and would weaken atomicity.

The same connection can observe its preceding PostgreSQL transactional DDL and
grants. There is no asynchronous initialization, separate read connection, cache,
external policy service, configuration-loading step or snapshot refresh needed
for this catalog comparison. Wrong role/target/schema detection is not supported
as the originating cause by this source/evidence. Other independent drift remains
a validation risk, not an asserted historical finding.

## 4. Smallest remediation and security review

The only production readiness change replaces lowercase `nullif` with uppercase
`NULLIF` in **both** expected catalog strings. The rest of the verifier is
byte-for-byte identical to its archived source, enforced by the new regression.

No `lower()`/case-insensitive comparison is added. In particular,
`'EAAG.ORGANIZATION_ID'` must not become equivalent to the exact lowercase GUC
literal. No arbitrary policy expression, fallback or alternative scope is accepted.
This is a fixed PostgreSQL 17.7 catalog representation contract, not a general
SQL equivalence engine.

| Invariant | Source disposition |
|---|---|
| Fail-closed readiness | Same `ready is not True` guard and exception; false/null/nonboolean reject |
| Mandatory verification | Same function and all callers retained, after DDL and before commit |
| Tenant scope | Same exact GUC literal, column, true flag and empty fallback; no case-folding of data |
| Target attestation | No role/database/cluster/marker/image/loopback checks changed |
| Roles, privileges, PUBLIC, RLS | No grant/revoke/role/policy/trigger/ownership change |
| Atomicity | No new connection, commit, retry, exception swallowing or fallback |
| Historical migration integrity | 001–008 SQL and source inventories unchanged and now preserved against the failed candidate |
| Failed deployment | Added explicit denial before upgrade resource/SQL dispatch; no target access |
| Domain/API boundaries | No domain/application/API/HTTP contract or product capability change |
| Production/acceptance | Production disabled; Gate A blocked; engineering not accepted |

No protected migration-history or architectural-contract change is needed, so
there is no outstanding approval boundary for this source correction.
**H08/009 is the remediation task identifier; database revision remains `acc01_008`.**

## 5. Fresh, upgrade and adjacent-entry-point analysis

- **Fresh 001–008:** corrected shared verifier runs on the installer transaction
  after 008 DDL/grants/ledger, before installation attestation and commit.
- **007→008:** `IsolatedRun.upgrade()` → `apply_authorization_successor()` performs
  target/predecessor checks, executes the same frozen SQL, advances the ledger,
  then calls the same verifier on its caller-owned transaction. This was subject
  to the identical mismatch; it is not a fresh-only prerequisite problem.
- **006→007→008:** unchanged chained upgrade obtains the same correction at 008.
- **Demo/bootstrap installer:** guarded `acc01_migrate.install()` delegates to
  `_install_schema()`; its context/attestation checks and default 008 target remain.
  No legacy/demo runtime operation is authorized by this source task.
- **Reattestation:** `IsolatedRun.reattest()` uses the same verifier only when
  checking 008; intentionally prepared 006/007 baselines do not require new objects.
- **Runtime Identity and IAM:** `iam_isolated_target.py` Identity and management
  verification, plus `acc01_target.py` IAM verification, keep their exact endpoint,
  authenticated role, target and capability checks and then use the shared
  corrected envelope.
- **Validation tooling:** `iam_p01_authorization_contracts.catalog()` and
  `iam_p01_postgresql_validation.IsolatedIamVerifier.verify_iam_on()` also inherit
  the fix. They are not invoked in this source-only remediation.

The adjacent source search found the broken normalized-string references only in
this shared verifier. The separate pinned diagnostic policy parser already handles
the catalog's NULLIF representation and is unchanged. Earlier static/source gates
do not establish a PostgreSQL catalog, execute the aggregate query or test physical
transaction visibility.

## 6. Why previous coverage passed; new regression inventory

Previous readiness tests supplied constant mocked scalar `False`/`True` and
checked that the exception branch was retained. Structural tests checked the
presence of policy/ACL checks and install ordering in source. Neither connected
the actual two reference strings with PostgreSQL's deparsed policy representation.
The diagnostic-parser tests accepted uppercase NULLIF, but did not call this
different verifier. Preflight verified files/hashes/modules/profile shape, not
PostgreSQL evaluation. Owner's successful source results are consistent with
this exact test gap; they do not prove the SQL comparator correct.

New `tests/identity/test_iam_p01_h08_009.py`, automatically included by the existing
Application gate's `test_iam_p01_h08*.py` discovery, authors these regressions:

| Coverage | Source/fake-port assertion |
|---|---|
| Exact originating defect | Frozen old query rejects the PG17 uppercase fixture; live query matches; exact two-literal diff |
| Correct envelope | Real verifier runs against a comparison-derived scalar, not a constant mock True |
| Missing/invalid scope | Missing clause, true/OR true, foreign column/GUC, uppercase GUC, wrong missing-ok flag/fallback reject in each clause |
| Missing/invalid envelope | Explicit absent/invalid metadata ports and false/null/1/string scalar results reject |
| Fresh 001–008 | Actual `_install_schema` dispatches all eight SQL sources as data; check precedes attestation marker and commit |
| Initialization order | 007 predecessor before 008; envelope called only after 008 dispatch and ledger advance |
| Transaction visibility contract | Fake connection identity and uncommitted state observed by the actual verifier |
| Fresh rollback | Actual `PreparationTrace.transaction()` rolls back fake DDL/ledger state on envelope denial; no commit |
| Valid caller-owned commit | Commit happens only after successful verification and transaction exit |
| 007→008 | Actual guarded successor calls corrected verifier on same uncommitted connection; does not commit |
| Upgrade rollback | Invalid envelope rethrows and restores fake predecessor revision through the actual trace wrapper |
| Preserved failed run | New failed run rejected before mocked Docker or SQL dispatch |
| Bootstrap/installer | Invalid attestation rejects before connection queries; valid guarded installer delegates owning connection |
| Runtime/tenant denial | Wrong authenticated role/foreign endpoint rejects before envelope; valid management still requires it |

These are authored tests, **not executed results**. The narrow Python fixture
models only the fixed regexp/string comparisons on ASCII catalog examples.
Other metadata predicates are explicit fake-port inputs; historical Alembic
execution, predecessor/body checks and Docker ports are isolated fakes.
No claim of SQL syntax validation, live ACL/RLS evaluation, real DDL visibility,
MVCC behavior or integration success is made. Existing protected PostgreSQL
regressions remain mandatory when Owner separately executes the workflow.

## 7. Changed-file inventory and justification

| File | Justification |
|---|---|
| `packages/persistence/src/eaag_persistence/iam_authorization_envelope.py` | Two fixed catalog reference literals; no other production predicate change |
| `scripts/iam_p01_permission_successor.py` | Preserve failed 008 run by explicit existing denylist |
| `scripts/iam_p01_isolated_owner.py` | H08/009 status/schema, exact archived 008 predecessor and fixed 127-path set; every unchanged predecessor row retains hash and size |
| `scripts/acc01-iam-p01-owner-validation.ps1` | Same new status/schema/count as Python; target remains 008 |
| `tests/identity/test_iam_p01_h08.py` | Update exact candidate count to 127 |
| `tests/identity/test_iam_p01_preservation.py` | Pin archived candidate, original verifier snapshot and unchanged 008 SQL |
| `tests/identity/test_iam_p01_h08_009.py` (new) | Root-cause, order/rollback, bootstrap, runtime and denied-scope regression contracts |
| `docs/13-development/acc01-iam-p01-handoff.md` | Point current source direction to this remediation; retain prior history |
| `docs/13-development/open-issues-and-validation.md` | Record Owner failure, confirmed defect, correction and remaining execution gates |
| This handoff (new) | RCA, security review, regression inventory, compatibility and Owner instructions |
| `docs/acc01-iam-p01-source-delta.json` | Authoritative successor candidate with recalculated changed-file fingerprints |
| `docs/acc01-iam-p01-h08-008-source-delta.json` (new archive) | Preserve exact failed manifest and original candidate hash, not relabel it |
| Original verifier snapshot (new archive; full path in §1) | Preserve failing source byte identity for regression comparison and auditability |

Candidate inventory: `iam-p01-h08-009-source-v1`, 127 file rows (10 changed and
117 preserved), inventory itself excluded; 11 exact H08/009 changed paths include
the inventory. The 123-path failed baseline plus four additional paths define
the exact candidate set. All unchanged predecessor rows must retain **both**
hash and byte count. SQL migration inventory, 008 source manifest and SQL hash
`39a5600bd947f3848307a84e5b9b554de4a0c1494cbdb9651cd43effac63cbc1`
remain unchanged. Source Inventory computes the current candidate fingerprint
from the authoritative manifest bytes; it is not embedded in that self-excluded
manifest or this hash-pinned handoff.

## 8. Exact next Owner command — supplied, NOT executed

No new validation cycle was performed in this task. When the Owner separately
elects to validate the completed source, use the existing canonical wrapper from
the repository root in an Owner PowerShell session:

```powershell
& .\scripts\iam-p01-h08-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-009-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd' `
  -RuntimeStages
```

This creates a **new** private parent; it does not continue the failed 008 run.
The exact approved image must already exist locally; no dependency acquisition,
automatic infrastructure repair or cleanup is authorized. Stop and retain all
evidence on any failure. Do not retry Prepare/upgrade/protected regressions there.

The same command with `-Upgrade` selects a separately new 007→008 baseline/run.
Adding `-UpgradeFrom acc01_006` additionally selects the historical chain.
These are separate Owner decisions, not an automatic loop. Do not supply
`-RunDirectory` for the failed H08/008 target.

Read exact installed Audit bodies and approve their hashes and a conservative
database bound only after independent review; hash display is not approval.
Review host-volume headroom separately. Supply the reviewed Browser executable
when prompted, or explicitly via `-BrowserExecutable`. Protected effects and
Browser execution are Owner-operated; none were performed here.

## 9. Remaining risks, assumptions and actual work performed

- No tests, validators (including foundation validation), SQL, Docker commands,
  migrations, runtime, Owner scripts, recovery or cleanup were executed.
- Source reads, the two non-secret diagnostic reads, PostgreSQL upstream-source
  reading, source edits and local source fingerprint bookkeeping are the only
  investigation/authoring operations. No Git staging, commit or push was done.
- Controlled PostgreSQL 17.7 is the representation contract. Other versions,
  quote/deparse settings or independently altered metadata are not newly approved;
  unmatched representations remain fail-closed.
- The historical aggregate does not identify every false conjunct. Additional
  catalog/security/runtime defects, SQL validity and behavior remain Owner
  validation items; the fix is not a claim that the next cycle must pass.
- The existing strict normalization is not a generalized semantic SQL-policy
  equivalence proof; extending accepted forms would need separate review.
- Live fresh/upgrade transaction visibility, actual ACL/RLS and private runtime
  denials, MVCC fence schedules, Audit integrity and full runtime journeys remain
  unexecuted in this task. Existing evidence is not retroactively called a pass.
- No migration-history/security-boundary change or unresolved source approval
  decision is necessary for the confirmed two-literal correction.

Final source status: **IAM-P01-H08-009_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
This is not engineering acceptance or runtime validation.
