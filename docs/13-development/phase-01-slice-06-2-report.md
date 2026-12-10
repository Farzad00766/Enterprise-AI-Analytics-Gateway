# Slice06.2 — Isolated audit runtime and migration-validation candidate

## 1. Actual repository baseline

**READY FOR USER-OPERATED READ-ONLY PREFLIGHT AND STAGED MIGRATION VALIDATION.**
This disposition is limited to reviewing and testing the isolated candidate, not production
acceptance or a claim that SQL has executed successfully.

Observed `main`, HEAD `a2340195c4a8b20f52a059a18c9f2f0fbac6c510`. Existing uncommitted
Slice06/06.1 work was preserved. The fresh [pre-change inventory](../slice-06-2-prechange-inventory.json)
contains 1,065 nonignored files. No fetch/pull or remote-server check occurred. Initial current
offline baseline actually passed **443/443** in `docs/slice-06-2-baseline-offline-results.json`.

## 2. Prior disposition and candidate history

The [Slice06.1 report](phase-01-slice-06-1-report.md) correctly superseded the original Slice06
READY claim and identified B01–B05. Its reports and failed/successful evidence remain unchanged.
User evidence says candidate `s06_001` is unapplied; no successful application artifact was
observed. No database verification was performed. Candidate corrections preserve
`down_revision = s051_001`; all previously applied migration files remain unchanged.

## 3. F01–F10 preservation review

| Finding | Current source and acceptance reference |
|---|---|
| F01 | Outbox policies still derive scope through immutable event FK; no nonexistent column |
| F02 | Writer INSERT/SELECT, event/outbox RLS and sequence rights retained; restricted owner transfer is provisioned/revoked |
| F03 | All event/outbox/claim-history reads and updates remain organization-scoped |
| F04 | Non-null explicit organization binding; platform/workspace/resource writes still fail closed |
| F05 | Split append/read/delivery logins and complete static capabilities; verification before checkout |
| F06 | Per-organization transaction lock and all-non-acked capacity check retained |
| F07 | Locked head acquisition before append; previous-head equality; database sequence returned |
| F08 | Equivalent retry returns original record before capacity/insert; conflicting content rejects |
| F09 | Executable reviewed stages in Python and PowerShell, no Docker/manual SQL |
| F10 | 383 = 376 published offline + seven current AuditBoundaryTests; no historical counts rewritten |

Source: `s06_001_audit.sql`, `eaag_persistence.audit`, and the exact offline/database test
references in the capability, blocker and test inventories below. Source preservation is
not executed RLS/atomicity evidence.

## 4. B01–B05 source-level closure

[Machine blocker matrix](../slice-06-2-blocker-matrix.json) distinguishes source remediation,
authored tests and pending actual database verification:

- **B01:** restricted capability paths, explicit organization, separate connection identities.
- **B02:** closed SQL canonical-field/metadata validation and direct invocation rejection tests.
- **B03:** explicit fixture consent, unique namespaces, no cleanup deletion, retained evidence.
- **B04:** actual synthetic table mutation shares physical transaction with event and outbox.
- **B05:** executable preflight/provision/verify/repeat and separate integration/regression stages.

All five are source-level validation candidates, **not database-enforcement-validated**.

## 5. Runtime capability inventory

[Full inventory](../slice-06-2-runtime-capabilities.json) records port, caller, adapter method,
connection identity, function, privileges, scope, transaction and rejection behavior.

Append calls `audit.append_head` then `audit.append_event` on one active transaction; the former
holds the organization lock until commit/rollback. Duplicate comparison, chain validation,
capacity inspection and event/outbox insertion are internal to append. `read_event`,
`delivery_row`, `counts`, `pending_events`, `transition` and `recover` cover remaining reads
and delivery operations. The adapter contains no direct audit-table DML.

## 6. Roles, privileges and SECURITY DEFINER review

| Identity | Purpose and exact ordinary capability boundary |
|---|---|
| `eaag_s06_audit` | LOGIN append/head/counts; fixture-only INSERT/SELECT `s06_test.mutations` |
| `eaag_s06_read` | LOGIN event/delivery readback and counts |
| `eaag_s06_dispatch` | LOGIN pending/counts/claim/ack/retry/quarantine/recovery |
| `eaag_s06_audit_writer` | NOLOGIN append/head owner; scoped events/outbox INSERT/SELECT; sequence USAGE/SELECT |
| `eaag_s06_audit_reader` | NOLOGIN read/count owner; scoped events/outbox SELECT |
| `eaag_s06_audit_delivery` | NOLOGIN delivery owner; scoped events/outbox SELECT; delivery-column UPDATE; claim-history INSERT/SELECT |
| `eaag_s02_migrator` | Existing privileged offline table/schema owner and fixture administration |
| `eaag_s02_admin` | Existing local provisioning authority, never a repository/runtime identity |

New roles are NOINHERIT, NOSUPERUSER, NOBYPASSRLS, NOCREATEDB, NOCREATEROLE. No runtime owner
memberships, audit table grants, DELETE, TRUNCATE, DDL or role administration are introduced.
The capability owners are not table owners and remain subject to RLS.

All eight SECURITY DEFINER functions have qualified relations, fixed `search_path=pg_catalog`,
PUBLIC EXECUTE revocation and explicit runtime callers. Internal `require_scope` is invoker
rights, executable only by the owners. No arbitrary SQL/dynamic operation interface exists.
`transition` has a closed four-operation registry, not arbitrary column assignment.

Provisioning temporarily grants owner-role membership to the migrator for function transfer;
the candidate grants CREATE on the new audit schema only during transfer and revokes it at
the end. Temporary memberships are revoked in provisioning cleanup, including migration failure.
`verify_privileges` checks function set, owners, search paths, callers, PUBLIC revocation,
RLS/table ownership, runtime direct grants, schema CREATE and role attributes/memberships.
These checks have not been executed against a database.

## 7. Database payload validation

[Field-by-field matrix](../slice-06-2-payload-matrix.json) covers all canonical AuditEvent fields,
nullability, bounds, Python validation, SQL types/checks, semantics and trust assumptions.

The closed append signature validates required/optional canonical identifiers, `v1alpha1`,
the 23 canonical categories, four outcomes, authenticated/unresolved actor combinations and
principal types, resource structure and bounded kind, finite timestamp range, digest shape,
scope shape/binding, and metadata. Flattened changed-field metadata must be an array of at most
256 distinct identifier strings; objects, nested values, duplicate fields and unexpected keys
cannot be smuggled through an arbitrary metadata parameter. Attempt/destination IDs are
separate bounded optional parameters. No public schema or action catalogue is extended.

Table NOT NULL/UNIQUE/scope/digest/state checks supplement capability validation. Some invariants
are capability-enforced rather than duplicated as table checks; ordinary runtime has no direct
INSERT/UPDATE path to bypass them. Privileged migrator modification is outside that boundary.

## 8. Scope and direct invocation trust model

Application authentication, authoritative TenantContext, central policy authorization,
trusted acquisition, transaction binding and database privileges remain distinct. The adapter
requires explicit `OrganizationId`, binds it transaction-locally and rejects foreign event
scope before SQL. Missing/mismatched bindings reject `42501`; scoped foreign-ID reads return
empty and foreign transitions return false without disclosing existence.

The profile is organization-only. All workspace writes deny until an owning-context
authoritative projection is reviewed; no caller-supplied workspace pair is accepted.
Platform/resource audit and global workers remain deferred. No foreign-context table reads
or production PEP/PDP integration were introduced.

As in Slice02, arbitrary SQL can change the runtime GUC: these controls protect against
missing filters and ordinary scoped mistakes, **not a fully compromised SQL-capable runtime**.
Audit Allow/success content creates no authority. The isolated fixture namespace is not proof
of real Identity/membership/policy authorization.

## 9. Delivery state machine

Pending → claimed increments attempts and records a fresh nonce plus database-clock lease
(1–300 seconds). Claimed → ack/retry requires the current nonce and unexpired database lease.
Retries retain attempt count. At most five accepted claims per event are allowed. Nonces are
retained in `audit.claim_ids`, preventing old nonce reuse after worker reconstruction.

Expired claims recover to pending using the database clock, clearing only current lease fields.
Pending or current claimed entries can be quarantined using three bounded reasons.
Quarantined/acked states cannot be reactivated by these capabilities; quarantine retains capacity.
Ack alone releases undelivered capacity. Stale/invalid state preconditions return false; malformed
operations reject `23514`. No ordinary caller can decrement attempts or set arbitrary states.

Transport remains synthetic, invoked outside a store transaction. Worker TTL/retry profile
is bounded; failed quarantine does not report a persisted transition. The existing memory
fixture is synthetic and does not establish database-clock expiry or persistent fencing.
Database acceptance is separately authored.

## 10. Capacity and chain preservation

Capacity remains **1,024 non-acked obligations per organization**, counting pending, claimed
and quarantined. It is not retained-storage bytes, disk management, retention or a production SLO.
Organization transaction locks serialize head/capacity decisions; capacity is checked after
equivalent duplicate recognition and before sequence/event/outbox insertion.

`append_head` acquires the same transaction-bound lock before head inspection; append rechecks
previous-head equality. READ COMMITTED is the supported isolated transaction profile, bounded
lock/statement waits apply, and there is no implicit retry. Existing SERIALIZABLE security
coordinators are untouched; this is not complete coordinator integration.

Database sequence values can have rollback gaps; each organization's predecessor chain is
verified against its last accepted event. No global commit order is promised. SHA-256 covers
the immutable domain canonical event, not an authenticated chain head. SQL checks digest shape
and predecessor equality; trusted Python computes/checks content digest on construction/readback.
A caller-supplied digest is not independent authenticity. Keys, external anchoring and privileged
whole-chain rewriting remain deferred.

## 11. Persistent duplicates

Equivalent IDs/content return original sequence/predecessor before insertion/capacity and
do not reset delivery state or allocate another event/outbox/claim. Conflicts reject `23505`.
Global event identity collision across organizations rejects without exposing foreign content.
Concurrent append and equivalent duplicate tests use independent transaction connections,
bounded barriers and final state assertions. Tested schedules remain authored, not executed.

## 12. Fixture ownership and safety

`tests/integration/audit/test_audit_postgresql.py` uses a fresh `af-<uuid>` organization namespace
per method with namespace-derived event/operation IDs. It creates no Organization/Workspace
records and deletes none. **Cleanup table list is empty**: all inserted synthetic rows are
retained, making repeated runs independent without erasing useful audit data.

Explicit runner consent is required before test setup; imports/discovery never read private
configuration or open connections. Exact `s06_001`, marker and restricted identities are checked.
Ordinary append runtime can only insert/read synthetic mutation rows under scoped RLS.
Privileged fixture-only operations use migrator: exact unique-ID claim expiry and a temporary
outbox CHECK excluding one fixture event for storage-failure injection; the named constraint
is removed in `finally`. Run database suites sequentially; do not parallelize fault-injection DDL.
A failed teardown remains a test failure, not a silently repaired database.

## 13. Real atomicity harness

Provisioning creates `s06_test.mutations`, separate from business contexts. A scoped operation
INSERT and append participant share the same physical transaction. Successful acceptance
independently reads exact mutation, immutable event and pending outbox, predecessor and counts.
Rollback/failures before intent, during payload validation, during actual outbox storage,
after intent, explicit rollback and capacity race inspect persisted state afterward.

The adapter also rejects a caught-but-aborted driver transaction rather than acknowledging
an implicit rollback as a successful commit. Ambiguous connection/commit outcomes still require
reconciliation; a connection loss is not proof of rollback. No production mutation is enabled.

## 14. Authored PostgreSQL acceptance tests

[Exact inventory](../slice-06-2-postgresql-test-inventory.json): **28 audit methods**, including
the original seven identifiers; **21 added**. All **161 PostgreSQL** methods are discovered only.
New tests cover direct malformed payloads/scope, exact roles/capabilities, foreign reads/
transitions, denied UPDATE/DELETE/DDL/role assumption, same/conflicting duplicates, chain/capacity/
claim races, stale ack, nonce reuse, retry/quarantine, real mutation failure triplets and
new-adapter recovery/lost-ack identity. Expected rejection markers complement exact assertions.

Original method IDs are retained and meaningful assertions strengthened. Defective assumptions
are corrected: sequence is not always 1; conflicting retry now changes content; expiry remains
valid while being fixture-expired; cleanup never deletes all audit data. No PostgreSQL test,
fixture, migration or preflight was executed by the agent.

## 15. Executable provisioning

`scripts/audit_validation.py`: independent `preflight`, `provision`, `verify`, `repeat` and
post-test read-only `capture` stages. Capture requires successful source-bound PostgreSQL
execution evidence and allows a later repeat to prove newly inserted audit rows are preserved.
Preflight is read-only and records safe row-count/content-hash snapshots plus existing security
boundary checks. Provisioning requires explicit migration and fixture-setup authorization plus
reviewed preceding source-bound evidence. It verifies the local admin identity before changes,
creates missing exact roles without rotating existing credentials, and migrates only `s06_001`.

New local credentials are generated into ignored private recovery state before role creation.
Existing configuration entries are preserved; conflicting pending credentials or role/config
mismatch fail closed. Private config writes use exclusive backup, staged write and atomic
replacement. Private backup/pending files remain for recovery and are never exported.
Windows operators must verify their directory ACLs; `chmod` is not a Windows ACL guarantee.

Before/after bounded snapshots compare existing Organization/Workspace/security rows and,
on repeat, audit/fixture rows. Existing security object privileges/policies/functions/roles/
memberships are hashed. A stage refuses changed data since the reviewed preceding evidence.
No actual preservation is claimed before user execution. Failures save safe categories, never
raw driver text, credentials or parameters. Oversized snapshots fail rather than truncate.

## 16. Migration guard disposition

`AUDIT_CANDIDATE_REVIEW_COMPLETE` remains **False**. Default direct migration invocation still
rejects before bind acquisition, as the existing guard test requires. Only the explicit
user-operated validation workflow supplies the reviewed `slice062-v1` Config attribute.
Offline tests cover this controlled candidate transition. The generic migration environment
still verifies the exact migrator/database/marker. This token is an engineering workflow guard,
not a secret or protection from a malicious privileged migrator.

Production composition rejects non-isolated mode independently; candidate migration permission
does not enable production authorization/audit/runtime.

## 17. Candidate hashes

[Exact before/after hashes](../slice-06-2-migration-hashes.json) compare against the fresh
prechange inventory. Only the unapplied `s06_001` candidate is corrected; accepted ADRs,
previously applied migrations and historical reports are not rewritten.

## 18. Actual offline validation

[Recorded commands/results](../slice-06-2-verified-quality-results.json):
**463/463 offline**, **80/80 audit**, **40/40 architecture**, **247/247 parity**.
These overlapping suites are not additive. Zero failures/errors/skips in closeout runs.
Ruff check/format, Mypy (116 configured files plus the provisioning script), import boundaries
(86 modules) and pip check all pass. PowerShell was syntax-parsed only; no stage ran.

Earlier attempts are retained: one static check detected SQLAlchemy interpreting a SQL regex
as a bind parameter (corrected); a quality run found RowMapping typing incompatibilities
(corrected by explicit mapping conversion); initial Ruff issues were corrected.

## 19. Historical parity

[Parity artifact](../slice-06-2-identifier-parity.json): **624 unique discovered** =
**463 executed offline + 161 unexecuted PostgreSQL**. All published 509, Slice06 568 and
Slice06.1 583 identifiers remain. All historical 376 and Slice06.1 443 offline IDs remain.
20 offline and 21 database IDs are added since Slice06.1. No discovery duplicates are accepted.

## 20. Foundation and file integrity

Foundation required JSON Schema/OpenAPI output: `docs/slice-06-2-foundation-results.json`.
Final exact comparison: `docs/slice-06-2-file-integrity.json`. Those artifacts record actual
counts/errors/warnings and intended changes. Historical successful/failed evidence, password
benchmarks, locks, accepted ADRs and user resources are preserved. Private ignored config was
not read by the agent. No staging, commit, push, dependency installation or database operation.
Foundation/static SQL checks do not prove executable SQL or deployed security.

## 21. VAL-017 and architectural direction

[VAL-017 matrix](../slice-06-2-val017-matrix.json) remains **Open** for storage/transport/
saturation/duplicate/tamper acceptance. Audit Management owns the records and delivery state;
FR-AUDITINTENT-001 and SEC-AUDIT-001 drive fail-closed scoped evidence. AUD-D01–D10 remain
the reconciled limited directions. ADR-020 requires central policy enforcement, ADR-060 permits
limited owned local participation, and ADR-048 is Analytical Trust Framework, not detailed
approval of cryptographic audit mechanics.

## 22. Remaining limitations

All database behavior, migration viability and privileges await actual user execution. Only
organization audit persistence and synthetic transport/mutation are supported. No production
event search, workspace/platform/resource audit, external delivery, real authorization,
exactly-once, process/power-loss durability, retention or privileged trust anchors are certified.
At-least-once redelivery retains identity; transport success is not destination persistence.
The platform-wide worker, production sizing/partitioning, quarantine operator release and
durable denied-operation boundary remain separately reviewed decisions; affected paths are
not activated.

## 23. Remaining blockers and readiness

No identified B01–B05 source blocker is waived for this **isolated validation candidate**.
Actual database acceptance is outstanding and must stop on any unexpected failure.
P1-011, P1-010 and prerequisites remain Partial; P1-012 Not started. VAL-001/002/006/013/016/017
and every other open issue remain Open. Gate A blocked; production audit, authorization and
protected runtime disabled.

## 24. Exact first authorized user command

After architecture/source/handoff review, from the repository root:

```powershell
.\scripts\run_audit_validation.ps1 -Stage Preflight -Tag pre01
```

Inspect its evidence before separately authorizing another stage. Follow the
[complete versioned handoff](slice-06-2-postgresql-handoff-v1.md); do not use the older Slice06
handoff or Docker provisioning scripts. Git publication remains a separate user decision.
