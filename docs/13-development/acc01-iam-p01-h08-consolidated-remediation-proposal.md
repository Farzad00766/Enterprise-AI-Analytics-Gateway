# H08 — constraint-path root cause and consolidated remediation proposal

Status: **HISTORICAL_PROPOSAL; SUPERSEDED_BY_OWNER_AUTHORIZED_008_SOURCE**.
The proposal below records the earlier findings and authorization boundary. The
Owner subsequently accepted SRC-001–004 and explicitly authorized the Audit-owned
MVCC fence and additive block-write trigger. Current implementation, source
inventory and unexecuted validation are described in the
[008 handoff](acc01-iam-p01-h08-008-handoff.md) and
[fence design](../03-architecture/acc01-iam-p01-h08-integrity-fence.md).
Statements below saying implementation is not authorized/authored describe the
proposal checkpoint, not the current source. No historical failure attribution,
executed validation or acceptance follows from that supersession.
Gate A BLOCKED; Production DISABLED.

## 1. Exact enrollment line 28

The frozen deployed-source candidate's function is at
`deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql:1226-1266`.
Its SQL SHA-256 remains
`62eb5dc2be0b02fa2c17438c54625f7004de94814e56d451774934afb38407f1`.
007 does not redefine enrollment. The historical deployed candidate is
`558bb24f61e5c0bcad1a8e4c1ba4f95bde3fb4569c85fcf98e59abcdb53fca6d`.

The opening `AS $$` is on file line 1228. The stored body starts with a newline.
Counting that as body line 1, body line 28 is file line **1255**:

```sql
INSERT INTO governance.iam_p01_platform_authorities(assignment_id,principal_id,operator_id,status,version)
VALUES(p_assignment_id,p_subject,p_operator,'active',1);
```

The VALUES line is file line 1256/body line 29. This statement precedes the
chain-lock call at 1257 and platform append at 1258. The function itself has only
two explicit 42501 guards, at file lines 1241 and 1248; line 1255 is neither.

This is the mapping of **pinned source**. Exact mapping of an installed frame also
requires the installed body to match that source. It does not associate an
uncorrelated frame with another historical error.

## 2. Complete valid_identifier path for that statement — SRC-003 confirmed

```text
session_user = eaag_fp005_operator; transaction = SERIALIZABLE
  -> governance.iam_p01_enroll_platform(text,text,text,text,timestamptz,text)
     SECURITY DEFINER, owner/current_user = eaag_s02_owner
     search_path = pg_catalog
       -> INSERT governance.iam_p01_platform_authorities
          assignment_id varchar(128)
          CHECK (organization.valid_identifier(assignment_id))
            -> organization.valid_identifier(text), boolean
               LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
               SECURITY INVOKER (default); no separate authority transition
               varchar input coerces to the only source-defined text signature
```

The CHECK is at `acc01_006:75-83`. It is stored with a function OID at table
creation: the enrollment root's pg_catalog-only search_path cannot substitute a
different unqualified helper. Runtime CHECK evaluation still requires function
EXECUTE. Ownership of the table or the Organization schema does not imply
ownership of every function in that schema.

Helper definition: `s02_001_organization.sql:5-8`. It uses length/regex built-ins,
returns only boolean and acquires no privileged identity. It has no explicit
function search_path; its SQL-standard RETURN expression is parsed at definition.
The source search found no overload or later ALTER OWNER/replacement for this helper.

**Ownership detail:** `CREATE SCHEMA organization AUTHORIZATION eaag_s02_owner`
does not SET ROLE. `_upgrade_base` runs s02 under the isolated installer connection;
the s02 wrapper directly executes its SQL without changing current_user.
Consequently this helper is installer-owned (`nexus_validation_owner` for the
isolated workflow), while Organization tables are explicitly transferred to
eaag_s02_owner. Historical standalone installer ownership can differ; it is not
silently adopted as the isolated installation.

ACL history:

| Source | Relevant effect |
|---|---|
| s02_001:138 | Revoke PUBLIC EXECUTE on all Organization functions |
| s02_001:143 | Grant Organization helper EXECUTE to s02_runtime/s02_platform, not s02_owner |
| canonical installer:232-240 | Grant valid_identifier(text) to s03_identity |
| s041_001:5 | Grant valid_identifier(text) to s041_governance_cap |
| s041_003 Python migration:13-20 | Grant valid_identifier(text) to s041_identity_cap for implicit CHECK evaluation |
| fp005_007:16-17 | Grant valid_identifier(text) to fp005_approval_owner |
| fp005_007:366-368 | Grant all three validators to fp005_execution_owner |
| acc01_001…007 | No corresponding grant to s02_owner |

Roles are NOINHERIT, no new owner membership is defined, and s02_owner is not a
superuser/BYPASSRLS substitute. Schema USAGE is available through schema ownership;
the missing prerequisite is **EXECUTE on organization.valid_identifier(text) by
eaag_s02_owner**.

**H08-SRC-003: CONFIRMED SOURCE-DEFINED MISSING_PERMISSION.**
The authority CHECK, principal CHECK, session CHECK during root UPDATE, operation
receipt CHECK, and Organization-membership principal CHECK share this root
dependency. A single exact helper grant covers the root without bypassing any
constraint or product permission check.

The reported `permission denied for function valid_identifier`, PID 81 and
timestamp `2026-12-24 14:14:07.507 UTC` are consistent with this mechanism.
They are **not a proven historical backend/statement/preparation association**.
SQLSTATE was not explicitly logged. Do not convert the earlier preparation
SQLSTATE into a purported SQLSTATE field of this uncorrelated server record.

## 3. Additional confirmed helper defect — H08-SRC-004

`acc01_006:23-26` adds business_timezone with a default UTC and
`CHECK(organization.valid_timezone(business_timezone))` to identity.principals.
The helper is defined at `s02_001:10-12`, is installer-owned, SECURITY INVOKER,
STABLE STRICT, returns boolean, and reads only pg_catalog.pg_timezone_names.
PUBLIC EXECUTE was revoked alongside valid_identifier. The canonical source grants
it to fp005_execution_owner, not these principal writers:

- **eaag_s02_owner**: P01 principal create/update and explicit preference validation
  (`acc01_006:1052-1057,1111-1112,1126-1127`).
- **eaag_s041_identity_cap**: principal suspend/reactivate
  (`acc01_006:568-569`). Historical s041_003 repairs valid_identifier only.
- **eaag_s03_identity**: existing principal writer in
  `packages/persistence/src/eaag_persistence/identity.py:186,229,260`; the installer
  gives this login only valid_identifier, not valid_timezone.

An unchanged/defaulted timezone does not exempt INSERT/UPDATE CHECK validation.
Successful bootstrap-owned fixtures do not prove the restricted writers can pass
those constraints.

**H08-SRC-004: CONFIRMED SOURCE-DEFINED MISSING_PERMISSION** for those exact
timezone-helper edges. This is separate from the enrollment authority INSERT,
which has no timezone column or timezone CHECK.

## 4. Implicit authorization closure inventory

Machine-readable composition:
`docs/acc01-iam-p01-h08-constraint-closure-matrix.json`.
It references the preserved explicit-operation/policy matrix and V2 function
edges without rewriting their fingerprints, and adds 26 implicit dependency rows.

The added inventory covers every P01-mutated table category:

| Mutated relation | Non-obvious authorization dependency |
|---|---|
| Identity principals | Identifier and timezone CHECK helpers; INVOKER immutable-principal and managed-lifecycle trigger |
| Identity sessions | Identifier CHECK even when revocation is the changed field; temporal/audience/version built-ins |
| Identity credentials | Built-in verifier/version checks and FK; no Organization validator |
| Platform authorities | Identifier CHECK before Audit; principal/operator FKs |
| Admissions | Distinct actor/operator, version, consumed default and FKs; no identifier helper |
| Operation receipts | Identifier CHECK, JSON/binding checks, actor FK, FORCE-RLS owner policy |
| Organization memberships | Principal identifier CHECK; transition and final coordinated-writer triggers |
| Workspace memberships | Status/version and scoped FKs; transition/coordinated triggers; no direct identifier CHECK |
| Audit events | Sequence default; canonical scope/actor/digest checks; INSERT plus RETURNING SELECT policies |
| Audit outbox | Pending/zero-attempt defaults; state CHECK; internal RI and policy-visible event |
| Platform chain | Singleton/digest/sequence checks; UPDATE read predicates; writer FORCE-RLS policy |

Read-only eligibility/session/role projections do not re-evaluate CHECK constraints
of the rows they SELECT. FK checks do not re-run all CHECK expressions on a referenced
principal, workspace or organization row. Internal RI triggers do not justify
granting runtime logins raw cross-context table rights.

Trigger EXECUTE is checked at creation under PostgreSQL's trigger rules; do not
add runtime trigger-function grants simply because a trigger fires. Nested
function calls inside a trigger still require the effective caller's privileges.
Relevant final trigger transitions:

- immutable_principal and immutable_record are INVOKER and use built-ins;
- managed_disable_guard is INVOKER; P01 lifecycle runs as identity_cap and root
  profile updates do not change status, preserving its short-circuit conditions;
- coordinated_writer_guard is governance-capability DEFINER, with an explicit
  principal_eligibility grant; use its fp005_006 replacement, not the older
  coordination-only session allowlist;
- Organization/workspace row-transition/hierarchy triggers belong to legacy
  creation/update executors, not P01 membership writes.

The SQL source search found no custom CREATE DOMAIN in this migration lineage.
Columns use built-in scalar/JSON types; no additional custom-domain validator was
identified. valid_policy_refs(jsonb) invokes valid_identifier as its caller, but P01
does not write Organization/workspace policy_refs. The approved legacy executor
has both exact grants; no valid_policy_refs grant to the IAM root is proposed.

## 5. Single successor proposal — acc01_008 (not authored as executable SQL)

Proposed version: **acc01_008**, exact predecessor **acc01_007**. This remains
H08; it is not H09 or a general migration service. No frozen SQL, diagnostic source
or historical manifest is edited. This section is an implementation specification,
not authorization to apply it.

### Preconditions

Use the established independently attested isolated installer/upgrade port.
Require exact 007 ledger, original pinned sources, expected helper signatures,
nonowner Audit roles, fixed capability owners, no unexpected overloads, and original
RLS/ACL envelopes. Validate the installed helper ownership/ACLs from existing V2
evidence; do not infer them from the logged unqualified name.

### SRC-003 — exact identifier dependency

Proposed persistent change only:
`GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) TO eaag_s02_owner`.
Do not transfer helper ownership, grant schema-wide EXECUTE, introduce SECURITY
DEFINER, grant role membership, remove CHECKs, or bypass the operator root.

### SRC-004 — exact timezone dependencies

Proposed persistent change only:
`GRANT EXECUTE ON FUNCTION organization.valid_timezone(text) TO
eaag_s02_owner, eaag_s041_identity_cap, eaag_s03_identity`.
The helper is a data-free predicate over the standard timezone catalogue; these
writers already reach the affected principal constraints. This grants no new
Identity mutation, tenant membership or product action. Other logins/PUBLIC remain
unchanged. No valid_policy_refs grant is needed by these P01 writers.

### SRC-001 — preserve SERIALIZABLE and integrity

Add a narrow `audit.iam_p01_integrity_status_serializable(text)` capability owned
by **eaag_s06_audit_delivery**, reusing its existing SELECT and scoped RLS on
audit.integrity_blocks, rather than granting the writer raw integrity-table access.

Required behavior:

1. Fixed pg_catalog search_path; current_user exactly delivery; session_user exactly
   management or operator; transaction isolation exactly SERIALIZABLE.
2. Validate p_org format and exact selected organization using the existing
   INVOKER scope predicate; reject missing/foreign scope before reads.
3. Use the same hashtextextended(org,6061) transaction advisory lock and established
   lock ordering; preserve bounded lock timeout behavior.
4. Return only `clear` versus `blocked` from scoped integrity-block existence.
   Verify the exact delivery SELECT policy and absence of unexpected restrictive
   policies so hidden blocks cannot be mistaken for clear.
5. Revoke PUBLIC/direct Identity/management/operator EXECUTE; grant only
   eaag_s06_audit_writer EXECUTE. No role memberships, runtime table rights,
   RLS disablement or historical READ COMMITTED helper relaxation.

Replace only the call in the successor definition of iam_p01_append_scoped.
Do not redefine integrity_lock/integrity_status used by historical callers.
Preserve append's owner, SECURITY DEFINER/search_path, validation, serialization,
duplicate, capacity, previous-head, event/outbox and failure semantics.

### SRC-002 — existing owning workspace projection

Replace the raw organization.workspaces lookup in the successor scoped append
with `audit.workspace_owned(p_org,p_ws)` for a nonnull workspace.
Verify the existing exact writer EXECUTE, reader schema/column grants and
selected-organization RLS. Keep missing/foreign workspace denied. No writer table
grant or new broad read policy is needed.

### Postconditions and atomicity

Before one transaction commits, check all exact helper grants, private revokes,
new helper owner/search_path/session/isolation guards, existing workspace projection
envelope, and unchanged tenant/Audit constraints, policies, roles and memberships.
Any temporary CREATE used for capability ownership transfer must be revoked before
commit, following the established installer convention. No lasting schema CREATE.
Advance exactly one ledger row 007→008 only after all postconditions. Caller owns
COMMIT; failure rolls back DDL/grants/ledger together. No automatic retry/adoption.

Future composition/runtime readiness must require 008 only after the approved
successor is implemented. Diagnostic V2 remains bound to historical 007 and must
not be reinterpreted as an 008 runtime verifier.

## 6. Regression and validation plan

Source-only tests authored:
`tests/identity/test_iam_p01_h08_constraint_contracts.py`.
They verify frozen-body line mapping and the constraint/ACL source evidence, not
the behavior of an unimplemented successor. No test execution is claimed.

Behavioral acceptance on **newly authorized isolated targets**, after implementation:

| Finding | Required positive and negative regression |
|---|---|
| SRC-003 | Operator enrollment succeeds through root; root authority/principal/session/receipt/member CHECKs execute; malformed identifiers still reject; direct operator/rootless table writes stay denied |
| SRC-004 | Root create/update accepts default and non-default valid timezone; lifecycle cap updates status and revokes sessions; existing Identity writer remains compatible; invalid timezone rejected, no old session resurrected |
| SRC-001 | Clear scoped append succeeds under SERIALIZABLE; blocked integrity, wrong selected org, unsupported session/isolation and missing helper privilege fail closed; historical READ COMMITTED API unchanged |
| SRC-002 | Same-org workspace succeeds through owning reader; nonexistent/foreign workspace denied; writer/runtime raw workspace reads remain denied |
| Atomicity | Force a legitimate post-provisional-insert failure: authority/event/outbox/head all roll back; mutation/receipt/event/outbox all roll back; stale head/version and concurrent revocation do not leave partial commits |
| Isolation | Same IDs in different organizations/workspaces; no foreign reads, writes, membership/admission or activity leakage; unchanged RLS/FORCE RLS and no PUBLIC/private capability exposure |

Fresh install: frozen sequence through 007, then 008 in the schema transaction,
**before** restricted enrollment fixtures. Verify schema, fixtures, enrollment,
Audit chain/outbox, permissions and denied edges under actual runtime identities.
Bootstrap success alone is not restricted-role proof.

Upgrade: create a separately authorized task-owned 007 baseline; verify source,
ledger, objects and retained synthetic data read-only; apply exactly 007→008
transactionally; verify preserved data and helper/role/policy/constraint parity;
then run the same positive/negative/atomicity suite. Replay and wrong predecessor
must reject. A 006 baseline follows unchanged 006→007 first, then 007→008.
Neither path reuses or modifies any preserved H05–H08 failure.

Owner must still separately review Audit body hash, capacity and protected
execution authorization. No automatic Prepare, cleanup, runtime or Production.

## 7. Evidence reuse and blockers

No new general inspector or diagnostic implementation is needed for SRC-003.
Existing V2 `functions` contains helper owner/ACL/secdef metadata; `schemaUsage`
and roles/memberships establish the relevant role envelopes. The exact unresolved
live question is whether root/timezone writers have the helper EXECUTE in the
installed 007 ACLs. The provided summary does not contain those records; reuse
the existing V2 JSON for Owner review rather than rerunning a broad diagnostic.

Historical error/frame correlation remains unproven and is not required to
recognize the deterministic source dependency defects.

This proposal completes the targeted CHECK/helper inventory for the modeled P01
write participants, but it does **not** close the previously requested exhaustive
authorization review of every transitive historical/readiness/application entry
point or replace behavioral validation. The inherited matrices intentionally
retain UNRESOLVED rows. Therefore
`ACC-01-IAM-P01-H08_CONSOLIDATED_REMEDIATION_READY_PENDING_OWNER_APPROVAL`
is **not claimed** until that broader closure and review of existing V2 helper
metadata are complete. No additional operational command is requested here.
