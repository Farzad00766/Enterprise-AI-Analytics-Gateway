# H08 targeted historical attribution and authorization review v2

Status: **TARGETED_DIAGNOSTIC_V2_AUTHORED; FULL_AUTHORIZATION_CLOSURE_INCOMPLETE**.
No tests, SQL, Docker, validators, migrations, runtime, cleanup or Git operations
were executed by the assistant. Gate A BLOCKED; Production DISABLED.

## New live evidence (Owner-reported)

The Owner successfully collected the v1 catalog inventory. s02_owner and the
Audit writer have audit schema USAGE. Existing log read succeeded; one
permission-denied text occurrence and zero row-policy text occurrences were counted.
Neither the denied object nor the specific failed enrollment backend was identified.
Zero observed RLS log matches is not an exclusion of RLS.

Deployed candidate remains
`558bb24f61e5c0bcad1a8e4c1ba4f95bde3fb4569c85fcf98e59abcdb53fca6d`,
run `nexus-val-d8b2281e149d4619b3c02175d5a6d150`.

## Actual new static findings — not enrollment attribution

### H08-SRC-001: incompatible nested transaction guard

`acc01_006_iam_p01_primitives.sql:429-440` requires SERIALIZABLE for
`audit.iam_p01_append_scoped`. At line 462 it calls `audit.integrity_status`.
`s072_001_audit_attribution.sql:59-62` defines that writer-owned wrapper as
`coalesce(audit.integrity_lock(p_org),'clear')`.
`s064_001_audit_integrity.sql:40-46` defines the delivery-owned lock with an explicit
READ COMMITTED-only guard that raises 42501 otherwise. No later replacement of
integrity_lock was located in the SQL source search.

Effective transition: management/operator session -> s02_owner root ->
audit_writer append/status -> audit_delivery integrity_lock. SECURITY DEFINER does
not change transaction isolation or session_user. A valid scoped call therefore
encounters an incompatible transaction guard after earlier checks succeed.
Classification: source-defined **POLICY_MISMATCH**. This affects scoped admission,
membership Audit and scoped read Audit, not platform enrollment.
Installed function-body comparison is required before declaring the same live defect.

### H08-SRC-002: workspace read bypasses the owning projection

`acc01_006:442-444` directly SELECTs organization.workspaces as audit_writer.
`s072_001_audit_attribution.sql:35-51` grants the two required workspace columns
to **audit_reader**, provides its RLS policy, and exposes the reader-owned
`audit.workspace_owned(text,text)` projection to audit_writer.
The source search found no corresponding direct workspace column/table grant
to audit_writer. Schema USAGE does not supply SELECT, and NOINHERIT/no memberships
does not inherit the reader grant. The direct workspace branch lacks the established
capability's authorization coverage.
Classification: source-defined **MISSING_PERMISSION** for the current direct read.
Preferred proposal is reuse of the existing owning projection, not a raw writer
table grant. It is not on the platform enrollment path.

### Other reviewed transitive boundaries

- Lifecycle updates run as s041_identity_cap with column-level status/version UPDATE
  and sessions.revoked UPDATE; principal_id SELECT supplies the revocation predicate.
- s041 governance capability reads coverage, assignments, roles, permissions and
  memberships under explicit capability SELECT policies, calling principal_eligibility.
- Managed-principal UPDATE trigger is SECURITY INVOKER. The lifecycle capability
  role short-circuits the guard; a status-changing non-capability root must satisfy
  its coordinated path. The trigger does not imply a new runtime grant.
- The coordinated membership/role trigger was replaced by fp005_006. Its final
  session allowlist includes management and requires SERIALIZABLE. The older
  s041-only allowlist must not be used as the current expectation.
- The Organization read capability has full workspace SELECT from acc01_001,
  so the newer parent_workspace_id/name projection does not establish a missing
  read-capability column grant.
- `audit.require_scope` is SECURITY INVOKER, not a delivery-owned SECURITY DEFINER
  transition. It must not be incorrectly checked against the definer-only edge list.
- Existing platform event SELECT, outbox policies, sequence and chain grants remain
  source-compatible as previously reviewed. The new Owner schema observations
  rule out the old missing-audit-USAGE hypothesis for the observed roles only.

## v2 historical log extraction

The existing inspector now retains sanitized historical records rather than just counts:

- Supported default PostgreSQL text prefix: exact server timestamp and numeric PID,
  with optional Docker timestamp; SQLSTATE retained only when explicitly logged.
- Categories: permission denial, row-policy violation, allowlisted source guard,
  or explicit 42501 of unclassified origin.
- Denied identifiers survive only if they belong to the fixed product-object
  allowlist. Unqualified names remain unqualified with explicit source candidates;
  no schema is guessed.
- PL/pgSQL frames retain only allowlisted function name, numeric line and structural
  operation. SQL statement content, parameters, user identities, tokens and payloads
  are not returned. Frame-like text inside an SQL string is not recognized.
- ERROR/CONTEXT/STATEMENT records are associated only with an exact timestamp/PID
  prefix match in the same captured Docker stream. A different timestamp, backend
  or unprefixed line breaks association. Unprefixed function frames are retained
  separately as **uncorrelated**, not silently attached by proximity.
- An exact enrollment statement plus its root function frame may identify a
  historical enrollment error record. It still does not identify the particular
  preparation attempt: the preserved preparation evidence contains no backend ID
  or server timestamp. The report never upgrades that to preparation attribution.
- A unique installed function body exactly matching pinned source permits mapping
  its PL/pgSQL line to a source file line. Different/overloaded bodies remain unmapped.
- A message-only guard ID is a candidate with `guardIdentityVerified=false`;
  verification additionally requires associated function context and a matching
  unique installed body containing that source guard.
- Bounded/unsupported formats, rotated/missing logs, insufficient prefixes or missing
  context remain explicit limitations. No logging configuration is changed.

Raw logs are never emitted or saved. The diagnostic only returns JSON to stdout.
No replay, application function invocation, policy evaluation or database mutation.

## Policy and matrix comparison improvements

The v1 matrix remains unchanged; its exact snapshot is preserved.
New operation contracts:
`docs/acc01-iam-p01-h08-authorization-operations-v2.json`.

The new contract has 36 individual schema/table/column/sequence/function ACL
requirements, five exact policy metadata/expression checks, two source defects and
positive/negative behavioral designs. The diagnostic also compares the expanded
function-edge list with live owner/EXECUTE/USAGE/secdef/search_path metadata and
compares installed bodies with the separately pinned reviewed SQL source set.
Passing ACL checks remain UNRESOLVED for full authorization. Matching negative
checks report INTENTIONALLY_DENIED; mismatches do not become an automatic grant.

Policy clauses now distinguish:

| Policy command | USING | WITH CHECK |
|---|---|---|
| INSERT | NOT_APPLICABLE | explicit, or implicit true |
| SELECT / DELETE | explicit, or implicit true | NOT_APPLICABLE |
| UPDATE / ALL | explicit, or implicit true | explicit; otherwise inherits USING if present |

This describes a policy's clause semantics, not whether an applicable policy exists.
No applicable policy means default deny; applicable permissive policies combine
with OR, restrictive policies with AND. Additional policies and data-dependent
subqueries still require review. Unsupported **present** expressions remain
unresolved; an absent inapplicable clause is no longer misreported as unknown.
INSERT RETURNING and UPDATE predicates still need separate SELECT visibility checks.

## Source snapshot preservation

The previous manifest remains unchanged at
`docs/acc01-iam-p01-h08-diagnostic-sources.json`, SHA-256
`8155ab0812e31c46b4cbe1edc12a2b2f9f929a717ff58a786b80618d16a36990`.
Its exact source files, matrix, manifest and inspector tests were copied to
`docs/diagnostic-snapshots/iam-p01-h08-v1/`, retaining original relative paths.
This is an archival snapshot, not a second runnable workflow.
The v2 diagnostic verifies those original source-file hashes before operations.

The separately versioned manifest is
`docs/acc01-iam-p01-h08-diagnostic-sources-v2.json`.
No historical deployed-candidate/source manifest is regenerated or rebound.

## Regression coverage authored (not executed)

Additional pure tests cover timestamp/PID association, unrelated-backend rejection,
parameter/PII exclusion, unknown identifier exclusion, SQL-string fake-frame rejection,
uncorrelated continuation handling, exact guard recognition and command-inapplicable
policy clauses. Existing source-pin/target-binding/no-replay tests remain.

Behavioral design: valid scoped append under SERIALIZABLE with integrity clear;
integrity-block denial; workspace owned/foreign/nonexistent checks through the owning
port; direct writer table access stays denied; authority/event/outbox/head atomicity;
receipt/mutation/Audit atomicity; last-admin coverage; stale head/version races;
all valid/invalid actor/session/tenant combinations and direct private-call denial.
These require a future explicitly authorized isolated behavioral target.

## Consolidated remediation proposal — not implemented

1. Provide an explicitly reviewed SERIALIZABLE-compatible integrity capability
   for the IAM scoped root, retaining partition selection, advisory lock ordering,
   integrity-block visibility and fail-closed semantics. Do not silently relax the
   historical READ COMMITTED API or change the IAM root's isolation.
2. Replace the scoped writer's direct workspace lookup with the existing
   `audit.workspace_owned` capability after verifying its exact grants and RLS.
   Do not grant the writer or runtime raw workspace-table access.
3. Use a reviewed additive successor only after Owner review of both findings,
   live installed-body checks and remaining authorization review. No migration
   identifier, permission change or deployment operation is authorized here.
4. Do not include an enrollment hotfix without attributable error evidence.

## Remaining closure limitation

The requested exhaustive static closure is **not complete**. The expanded reviewed
edge set and matrix comparison do not cover every authentication/runtime adapter,
historical trigger/CHECK, function overload, negative PUBLIC ACL, cross-tenant
predicate or all applicable policy combinations. The tool reports
`staticClosureComplete=false`; no READY or historical failure-attributed milestone
is claimed. Further static review is still required independently of Owner diagnostics.
