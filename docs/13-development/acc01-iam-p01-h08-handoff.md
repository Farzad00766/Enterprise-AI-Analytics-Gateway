# ACC-01-IAM-P01-H08 — consolidated permission successor

> **Historical 007 handoff.** The current Owner-authorized consolidated successor
> is documented in [008 handoff](acc01-iam-p01-h08-008-handoff.md). Its new candidate
> requires 008, not the 007/93-path contract below. The deployed 007 candidate is
> archived unchanged in `docs/acc01-iam-p01-h08-007-source-delta.json`; diagnostic
> V1/V2 remain historically bound and are not 008 runtime verifiers.

Status: **ACC-01-IAM-P01-H08_SOURCE_CONTRACTS_RECONCILED_PENDING_OWNER_VALIDATION**.
Gate A BLOCKED; Production DISABLED. No tests, validators, builds, Docker/SQL,
migrations, runtime, cleanup, dependency installation or Git writes executed
by the assistant. Owner runtime/engineering acceptance is not claimed.

## Confirmed diagnosis / evidence continuity

Owner's original H08 inspection returned READ_ONLY_EVIDENCE_COMPLETE and
CATALOG_PROVEN_ROW_POLICY_MISMATCH on the exact H07 target. Schema USAGE
correction was observed true. Historical writer policy decisions: authentication
and resource-read allowed; role-assignment, principal-change and authorization-
denied denied for platform/v1alpha1/NULL-org/NULL-workspace rows.
This proves the catalog incompatibility, NOT a matched historical backend stack.

The separately observed missing activity EXECUTE is reachable through
Identity's SECURITY DEFINER read root (effective eaag_s02_owner), not enrollment.
H07 source candidate SHA:
`08058073b98d2afc3c5e1570ad8dd471a74b6b1755e481d8e1168a0a8ca69fd6`.
Its exact manifest is archived at `docs/acc01-iam-p01-h07-source-delta.json`;
H05/H06 archives remain preserved. The H07 006 SQL is NOT edited by H08.

Preserved failed targets, refused by new protected SQL regressions/upgrade port:

- nexus-val-65c925595cbb4ed9a0cc12e384aa9edf (H05).
- nexus-val-a17a9c8cc13d471aae1b9fcd069e79d1 (H06).
- nexus-val-dd4f7d666d774e22b32e49ea444e3a64 (H07).

No old ownership label, candidate, revision, credential, policy or evidence was
rewritten. Retained acc01_005 remains forbidden. No diagnostic cycle requested.

## Versioning, installation and upgrade contract

New migration: **acc01_007**,
`deployments/local/acc01/migrations/acc01_007_iam_p01_permission_boundary.sql`.
Exact predecessor: acc01_006. Its own hash manifest is
`iam-p01-permission-sources.json`; the complete migration inventory also pins it.

Fresh canonical installer order is unchanged through 006, then applies 007,
advances exactly one ledger row and verifies permission readiness in the same
schema transaction, BEFORE installation attestation, fixture/enrollment roots.
An error rolls back the schema transaction, not a partially acknowledged 007.
All isolated runtime/Identity/IAM verifier revision expectations are now 007.
Missing policy/private edge rejects readiness; 006 does not silently qualify.

Supported upgrade application port:
`iam_p01_permission_successor.apply_isolated_successor(connection, ownership)`.
It verifies original resource IDs/topology, exact owner numeric-loopback URL,
active caller-owned transaction, database/session/current user, live cluster,
marker/installation and exact 006 ledger. It pins 007 SQL, updates exactly one
ledger row, then checks successor readiness. No COMMIT or file/attestation
adoption inside the port. Replay, wrong predecessor and all failed targets are
refused. Caller must independently authorize a NEW isolated fixture target and
own rollback/commit and successor attestation publication. No public upgrade
CLI is added; no in-place recovery of any failed run is supported.

The old retained/demo write CLI is explicitly disabled rather than allowing
the new revision constant to mislabel an old 005->006 operation as 007. Its
read-only verify mode remains; no retained write is authorized by H08.
This does not implement a general database migration service.

The canonical Owner workflow now supports both a fresh 007 install and a separate
real 006→007 upgrade on a newly planned target. The upgrade creates its own 006
schema/fixture baseline without invoking the 007 runtime verifier or enrollment
before the 007 permission successor is applied. It then enrolls the synthetic
fixture and verifies Audit history. The path is authored, not executed; historical
deployments remain forbidden and no retry/adoption is supported.

## Exact correction and row contract

Added a separate permissive INSERT policy for ONLY eaag_s06_audit_writer; the
original FP004/FP005 policies are not changed. Its complete WITH CHECK requires:

- platform scope, NULL org/ws, schema v1alpha1;
- reason iam-p01, authenticated human principal, internal classification,
  empty changed fields, no execution/policy/attempt/destination metadata,
  no resource revision;
- operator session + role-assignment + identity.management.enroll + succeeded
  + nonnull principal resource; OR
- management session + principal-change + exactly identity.create/update/
  suspend/reactivate/sessions.revoke + succeeded + nonnull principal resource; OR
- management session + authorization-denied + denied + no resource disclosure
  + exact closed IAM-P01 action list already accepted by the owning Audit writer.

No wildcard event/action, arbitrary platform scope or automatic permission
grant. Membership-change/subject-admission success remains scoped, not newly
admitted as platform success. Existing authentication/resource-read behavior
stays under its historical INSERT policy. Scoped event policies are unchanged.
Only existing owning Audit capability executes these inserts; runtime still
has NO table or sequence access and NO direct private append EXECUTE.

Activity: exact EXECUTE to eaag_s02_owner, explicit revoke from PUBLIC and
Identity/management/operator login roles. Existing owner eaag_s06_audit_writer,
SECURITY DEFINER, fixed search_path and current-session/permission/target-scope
checks remain. Authorized route is `identity.iam_p01_read`, not direct Audit RPC.

## Complete permission-boundary matrix

All roles below retain existing non-superuser/non-bypass flags. Owning
capabilities are NOLOGIN/NOINHERIT, without runtime memberships.

| Reachable operation | Effective role / private edge | Schema/ACL/data | Policy/transaction boundary |
|---|---|---|---|
| Platform enrollment | operator -> Governance secdef eaag_s02_owner | governance/identity/audit USAGE; principals SELECT + locks; authority owned SELECT/INSERT | distinct active humans; SERIALIZABLE root; no implicit membership/role entitlement |
| Subject admission | same operator/root | private Organization active port; owned admission rows; private scoped-head/append | org-selected root; scoped canonical event; same transaction |
| Create/update/read/receipt | management -> eaag_s02_owner | identity owned tables; closed authenticate/require/record-receipt functions | current session + Policy + SQL permission; expected version/receipt/Audit binding; one mutation root |
| Lifecycle suspend/reactivate | root -> eaag_s041_identity_cap | exact lifecycle EXECUTE; Identity data via existing capability | existing lock_subject_organizations -> Governance continuity functions; SERIALIZABLE, no self-lockout; sessions revoked monotonically |
| Required authority coverage | root -> eaag_s041_governance_cap | existing continuity and coverage projections; existing owning policies | complete permission coverage on one eligible subject; no broad owner bypass |
| Membership mutations | root owns member tables | generic scoped policies, transaction-local org selected AFTER permission | Organization/workspace explicit authority; inherited hierarchy not new membership grant |
| Organization/workspace eligibility | eaag_s051_organization_read | owning SELECT grants/policies, private org-active/subject-org/workspace-effective | org-bound ancestor walk, depth/cycle/active root; runtime direct private helpers denied |
| Platform Audit append | root -> eaag_s06_audit_writer | audit USAGE + exact append EXECUTE; events SELECT/INSERT; sequence USAGE | historical SELECT admits platform types; new exact INSERT contract; writer remains nonowner under enabled RLS |
| Duplicate detection/RETURNING | same writer | event SELECT + INSERT already present | historical platform SELECT has no identity-only event-type filter; role-assignment visible for duplicate conflict |
| Platform chain lock/advance | Audit writer-owned secdef functions | existing chain SELECT/UPDATE; no runtime table access | singleton writer FORCE-RLS, previous head/digest and monotonic advance; root atomicity |
| Outbox obligation | same writer | outbox SELECT/INSERT, event FK | historical platform EXISTS sees newly inserted authorized event; pending/zero attempts; no new outbox policy |
| Scoped append/head/integrity | same writer -> integrity_status -> delivery-owned integrity_lock | existing scoped Audit policies and private helper EXECUTE | org-selected advisory lock; integrity block; no broadened platform policy applied to scoped rows |
| Activity | Identity read root -> Audit writer | newly exact root EXECUTE; private Audit table SELECT | authenticated platform/scoped activity permission + owning member lookup; no credential/actor metadata body returned |
| History/AuditReview/capacity | separately authenticated eaag_s03_identity -> writer secdef bounded history | exact bound/page EXECUTE; owner separately reads capacity metadata | READ COMMITTED, READ ONLY; closed TextClause routing, no SET ROLE/impersonation |
| Runtime readiness | Identity and management verifier | exact 007 attestation + existing role/private ACL envelopes + new permission metadata | missing successor fails; no Memory fallback; readiness is not a Policy Allow |
| Generic platform/scoped role assignment/revocation | NOT P01 entry points | intentionally unavailable | P02 scope, not added by this remediation |

Intentionally prohibited: all runtime direct event/outbox/chain writes, direct
activity/append/head calls, PUBLIC function exposure, schema-wide grants,
role membership, BYPASSRLS, disabled FORCE RLS or broader tenant predicates.
Organization FORCE-RLS and Audit nonowner-RLS contracts stay distinct.

No new architecture: accepted local participant direction ADR-060 and
VAL-AD-001, IAM-P01-OWNER-AUTH-001, IAM-AD-011/012, IAM-UJ-001/002/003/010/011/015.

## Inspector / UNKNOWN read forms

Closed AST recognizer now accounts for grouped textual coercions and ARRAY/IN/
ANY deparsing, exact literals, AND/OR structure, IS [NOT] NULL and literal jsonb.
It recognizes original identity-only INSERT, exact org-scope equality, the
historical platform SELECT expression and the hash-pinned 007 INSERT predicate.
No SQL evaluation in the diagnostic; no loose substring matching, arbitrary
identifier execution or dropping meaningful literal whitespace.

Unknown predicates, casts, extra conditions, functions or altered literals stay
UNKNOWN. A 007 row decision cannot be inferred from event type alone: the
inspector returns SUCCESSOR_REQUIRES_FULL_ROW_AND_SESSION_ROLE. SQLRegression
checks the actual predicate ONLY after exact pinned-source AST equality on a
new verified target, with bound synthetic row values and real authenticated
sessions, in READ ONLY transactions. This is a fixed test, not a policy evaluator
entry point exposed to the product. Redacted AST shape/hash evidence is retained.

## Regression coverage authored (NOT EXECUTED)

- Source/port tests: 007 hash and exact predecessor; frozen 006 bytes; no policy
  replacement/broad grant; fresh 006->007 ordering; missing readiness rejection;
  supported upgrade no-commit and refusal of old/incorrect target/replay.
- Structural inspector tests: original/corrected PostgreSQL deparse forms;
  textual/array/name/jsonb coercions, IN/ANY equivalence, platform/scoped SELECT;
  altered literal/unknown/extra predicate stays UNKNOWN.
- SQLRegression: actual original + new policy ASTs; all five supported principal
  writes, enrollment, denial; existing authentication/resource-read; forbidden
  event/action combinations; invalid platform/org/ws/schema/classification/
  metadata/resource/outcome; exact role differences; direct activity/append ACLs
  denied. Read-only synthetic predicate tests do not themselves prove INSERT.
- Protected application tests provide real successful enrollment, principal
  create/update/lifecycle and denied Audit INSERTs, operator subject admission,
  scoped membership mutations, same-ID cross-Organization/workspace isolation,
  authorized platform/scoped activity via Identity root, revoked-session denial,
  serialized mutations, coverage, and final canonical history/outbox continuity.
- Existing deliberate duplicate Audit identity forces failure AFTER provisional
  authority insertion; snapshot proves authority/event/outbox/head/memberships/
  assignments roll back together. No RLS/trigger/grant modification induces it.
- Corrected a source-proven negative-test typo: SQL `'0'*64` would raise an
  unrelated operator error; now `repeat('0',64)` reaches authentication denial.
- Coverage rejection assertion now expects the public InvariantViolation mapped
  by database_call for SQLSTATE 23514, not an already-translated DBAPIError.
- Preservation includes exact H05/H06/H07 manifest archives and frozen migrations.

Existing source gates, contract checks and MemoryHTTP regression gates are
reused. No frontend or music/visual assets are generated or modified.

## ONE next Owner-operated action — source/compatibility gates only

The previous consolidated run stopped at SourceIntegrity before Prepare. The
preserved report pins the failing inventory SHA; the source assertion and that
inventory establish the expected/observed status below. The baseline matched.
Reconciled source contracts now pin the
requested H08 lifecycle status, baseline, acc01_007 target, the 93 task paths,
the exact preserved predecessor set and the exact H08 changed-path subset. The
H07 manifest remains preserved and is no longer misclassified as H08-changed.

Run only the source and non-deployment compatibility gates below. This mode does
not inspect Docker, create a private parent, connect to SQL, migrate, start a
runtime, approve Audit values or clean up. Do not start a fresh/upgrade Prepare
until this command exits 0.

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$ErrorActionPreference = 'Stop'
pwsh -NoProfile -File .\scripts\iam-p01-h08-owner.ps1 -OwnerRun -SourceGatesOnly
if ($LASTEXITCODE -ne 0) {
    throw 'H08 source/compatibility gates stopped; preserve evidence; do not Prepare or retry deployment.'
}
```

Source-only ends after SourceIntegrity, Preservation, Application, Boundaries,
Contracts, MemoryHTTP, Domain and Console. Future full validation additionally
requires the local image-digest check; Preflight; ONE fresh
Prepare to 007; SQLRegression (preserved as permission-validation.json);
AuditReview; interactive explicit approval (installed body hash + positive
conservative Int64 database bound); protected PostgreSQL functional/security/
atomicity suite. Every native call has an explicit exit-code guard; the new run
directory is captured uniquely and printed; failure preserves evidence and does
not retry or Cleanup. `-Upgrade` performs the same gates but creates a fresh 006
baseline, verifies the absence of the 007 policy and activity grant, applies the
007 successor transactionally, then runs SQLRegression/AuditReview before the
same approval checkpoint. A 006 baseline does not use the 007 runtime verifier
before the successor is applied; after the transactional upgrade it enrolls the
synthetic fixture and verifies Audit history. `-RunDirectory` continues without
repeating Prepare but re-runs SQLRegression and binds it to the existing
run/candidate/revision rather than trusting an existing JSON file. Owner evidence
paths from the existing runner are preserved.

Acceptance of this bounded candidate requires all those gates passed on the
exact H08 manifest, committed schema/fixtures/enrollment diagnostics, 007 ledger
and permission checks, no denied/direct table leak, successful activity and
unchanged old environments. A failure is not permission for another Prepare or
an incremental grant on a failed target.

The wrapper does not claim Start/Restart/HTTP/Browser execution: final integrated
product acceptance still uses existing Start, DurableHTTP, RestartValidation,
Browser and Seal with explicit exit guards and reviewed browser executable.
Console/visual rebuild is unnecessary for this source delta. Successful structured
SQLRegression output is preserved as fresh `permission-validation.json`; Seal's
explicit non-secret allowlist includes it. Runner stage evidence remains separately
registered by the existing isolated workflow. This is source-authored evidence
collection, not a claim that sealing or runtime validation has occurred.

## Remaining limitations

No H08 runtime result, upgrade execution, engineering acceptance or production
readiness exists yet. The code only authors the requested candidate and tests.
The three failed deployments remain preserved. Upgrade port does not publish
an attestation and cannot be used to adopt any old failed run into this candidate.
Historical error-stack correlation remains unresolved; catalog proof suffices
for this explicitly authorized correction and is recorded as such.

## Source-contract reconciliation (Owner validation pending)

The preserved Owner evidence is
`C:\Users\user\AppData\Local\Temp\opencode\acc01-iam-p01-validation-11ef184d6889424f818859890c3c759b\report.json`.
It reports SourceIntegrity failed, no sub-check results, and inventory SHA-256
`461b7af2665ef519d70117b0e9aa79a4e719d1ade3ab1f84d31ae5827d04cca6`.
The original assertion expected
`ACC-01-IAM-P01-H08_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION`;
the inventory declared
`ACC-01-IAM-P01-H08_VALIDATION_INFRASTRUCTURE_COMPLETE_PENDING_OWNER_EXECUTION`.
Both baseline values were `9ce8e8944783296704c2366d16ebf4ff8ef666a6`.
The cause was lifecycle metadata changed without reconciling its consumer;
the failure was not evidence of a baseline change.

Confirmed associated defects corrected in this source reconciliation:

- H07 archive incorrectly appeared in H08 changed-path metadata despite being preserved.
- Python candidate verification lacked fixed status/baseline/count/predecessor contracts.
- Wrapper returned subprocess output and its result object on the same pipeline.
- Run-directory capture used regex group 1 (label), not group 3 (path).
- 006 baseline invoked 007 readiness, broken pre-successor enrollment, and the 007 Audit reader.
- Upgrade attempted to recreate preparation diagnostics and used disallowed operation codes.
  Separate fresh `upgrade-diagnostics.json` preserves the original preparation evidence.
- SQL regression accepted only the fresh checkpoint, not completed upgrade.
- Upgrade duplicated regression/review execution; wrapper now owns that sequence once.
- Continuation trusted existing permission evidence; it now verifies SourceIntegrity,
  re-runs read-only SQLRegression and requires run/candidate/007 binding.
- Advertised Prepare006 PowerShell stage had no handler; removed. The bounded
  `prepare-006` Python action remains an internal part of explicit Upgrade.
- Private-parent prefix allowed sibling names; now requires a direct protected child.
- Source-only dispatch now stops before any Docker/private-parent/deployment action.

The 006 source manifest deliberately still identifies 005→006; the separate 007
permission manifest identifies 006→007. Neither is a stale final-runtime revision.
Historical diagnostic inspectors deliberately retain their exact 006 targets.
The migration inventory is a hash inventory, not execution order; installer
execution remains 001…006 then optional 007 with exact ledger transitions.
No frozen migration, historical manifest or deployment evidence was modified.

New inventory-negative tests and wrapper/upgrade source-contract tests are in
`tests/identity/test_iam_p01_h08.py`; authored only. Source fingerprints are rebound
only for specifically edited files, not unrelated rows. The manifest excludes
itself from file rows; its byte SHA remains the run candidate identifier, never
an observed value automatically approved for a pre-existing run.
