# FP005 S06-H02 — authorized engineering resolution, development integration checkpoint

The Owner's ENG-GOV-001/ENG-LAB-001 authorization resolves the previous profile/
approval design authority questions. Those decisions are NOT requested again.
S06-AD-039–045 records current authority; prior blocked reports remain historical.

## Engineering design selected under delegation — not yet implemented

Ordinary Identity remains eaag_s03_identity / READ COMMITTED, existing coordination
role remains NOLOGIN. Choose a separate non-superuser/NOBYPASSRLS/NOINHERIT/no-role-
membership `eaag_fp005_management` login, SERIALIZABLE only, exact closed execution
functions only; no direct tenant/Audit/approval table privileges. Name selection
is delegated, not a new Owner question. No management credential has been
generated/provisioned yet; lab credentials so far are admin and ordinary Identity.

Prefer a protected durable approval record owned by an existing owning persistence
boundary, not a signed token/PKI. A bounded trusted issuer adapter integrates
existing OperatorAuthorization, canonical PDP, authenticated actor/operator,
active actual target subject and exact operation/resource/expected-version facts.
It must persist one immutable approval identity bound to actor/operator/subject,
operation/org/workspace, Policy reference, canonical intent reference, issuance/
validity and consumption. Exact record API/schema belongs to fp005_006 source,
not an unversioned script or public general-purpose approval service.

Management may only verify/consume through a closed function that re-reads the
protected authoritative record and current Identity/Policy/lifecycle facts under
SERIALIZABLE locks. Arbitrary IDs/booleans/GUCs are selectors, never approval.
Issuer credential and direct record writes are unavailable to management/ordinary
Identity. A trusted issuer path is a bounded role in the existing authorization
architecture, not a second Policy engine or canonical Audit chain.
Consumption, business mutation and canonical success evidence must commit
atomically; rollback preserves unconsumed authority subject to validity checks.
Unknown commit forbids automatic retry/reissue; duplicate consumption cannot
grant repeated execution. No business replay/recovery journal is added.

This is the selected design direction. No approval table/issuer/login SQL, runtime
adapter or consume implementation is claimed complete in this checkpoint.
All previous SEC01 actor/scope/Policy/Audit requirements remain; production
credentials and operational activation are not authorized.

## Work state

ENG-GOV-001 normative policy source completed; byte-preservation manifest schema
is retained, with prospective category-specific evolution rules. No protected
implementation needed modification in this run.

ENG-LAB-001 actual owned Docker PostgreSQL17.7 created. Actual Alembic migrations
ran through fp005_003. The next unchanged historical revision fails at CREATE
FUNCTION with SQLSTATE42703; transaction rollback preserves fp005_003.
See [lab source failure and exact repair decision](postgresql-development-integration-lab.md).
Actual baseline negative SQL tests are separate from offline preservation.

H02/S06 remain INCOMPLETE. The blocker now is immutable historical migration
creation failure, NOT login/profile/approval design authorization or Option D.
Forward fp005_006 cannot execute after a predecessor that cannot be created
without an explicit new-install repair policy. Historical SQL was not edited or
silently transformed; function body checks/constraints/triggers remain enabled.

## Requirement/evidence and validation debt

| Requirement | Evidence / status |
|---|---|
| Current candidate integrity | All before/final bindings/status/snapshot verification; exact manifests |
| Governed accepted-source evolution | engineering-governance-evolution.md, category and delegation matrix |
| Isolated lab | Docker labels, new mount, loopback binding, image/version, marker/role verification |
| Clean migrations | Actual success through fp005_003; actual failure fp005_004; latest-head baseline BLOCKED |
| Runtime login/security basics | Actual tests/eng_lab/test_fp005_lab_security.py; closed baseline checks only |
| CAP-01..20 full S06 envelope | NOT EXECUTED; missing fp005_006 implementation and failed predecessor |
| Approval forging/replay, management actor/subject substitution | Requires protected approval source/runtime and repaired lab baseline; no simulated PASS |
| RLS/cross-tenant correctness beyond direct access denial | Requires fixtures/current capability; direct privilege denial is not proof of full RLS |
| Concurrency/SERIALIZABLE failures/managed lifecycle | Requires capability/runtime integration; not transferred away as accepted |
| Formal S07/S08 | NOT_STARTED, development lab is not phase acceptance |
| Production readiness | DISABLED, not authorized or established |

Routine implementation blockers no longer need per-file approval. The remaining
decision is Owner-reserved because existing policy still explicitly keeps
historical migration sources immutable. Minimum: exact fp005_004 new-install
creation repair/compatibility policy with before/after hashes and no weakening of
runtime checks, or an explicit bounded exception to correct that historical
candidate. Do not approve actual production migration/data change.
