# ENG-GOV-001 — controlled engineering evolution

Status: Owner-authorized normative engineering policy for ENG-GOV-001,
ENG-LAB-001 and FP005-S06-H02. Not a product feature, production permission,
formal S07/S08 start or change to accepted product/security behavior.

## Authority and classification

Acceptance fixes a behavioral/security baseline, not immutable implementation.
Within these authorized packages, engineers may refine internal interfaces,
adapters, DI, lifecycle, SQL capabilities, tests and accepted implementation when
necessary. Every changed accepted path must retain before hash, affected
contracts, reason/security impact and actual regression evidence in the candidate
increment. This replaces file-by-file Owner approval for routine covered changes.
It does NOT permit silently dropping existing protected bindings.

| Category | Rule |
|---|---|
| Historical evidence | Immutable; append new provenance, never convert offline results to live evidence |
| Production-applied / externally released migrations | Immutable source/hashes/predecessors; forward-only approved revision |
| Published compatibility migration baselines | Immutable even if no production use is evidenced; do not infer repair authority from lack of deployment |
| Unpublished candidate migrations | Narrow creation-time repair only with explicit authority, release-classification evidence, original bytes, exact diff, before/final hashes, compatibility analysis, required regressions and candidate reconciliation |
| Disposable development-lab migrations | Disposable execution target does not make released source editable; unpublished candidate rules still apply |
| Security/architecture invariants | Preserve or strengthen; material change is Owner-reserved |
| Accepted implementation | Evolvable under recorded bounded scope, impact analysis and regression |
| Candidate implementation | Editable within authorized contract; no false completion claims |
| Development/integration infrastructure | Synthetic, isolated, reproducible; task ownership and destructive-operation guards |
| Production configuration/assets | No access/deployment/credentials/data/activation without explicit authority |

Existing manifest rows remain the byte-preservation authority until a changed
path is explicitly reconciled. A legacy protected implementation row may be
reclassified only with its original row/hash preserved, new category, scope,
reason, final hash and evidence. Historical evidence and released/published
migration baselines never become editable implementation. The explicit current
Owner exception covers only the unpublished fp005_004 creation-time alias repair,
not arbitrary migration rewriting. No bulk deletion/reclassification or extra self-binding
exceptions. Existing images/resources and unrelated work remain untouched.

## Delegated versus reserved

Delegated: internal design/interface refinement, adapters/DI, connection cleanup,
least-privilege implementation, SQL composition, diagnostics, test infrastructure,
regressions, controlled refactoring and necessary cross-module integration.
Reserved: material product/public compatibility changes, new unapproved trust
boundaries/privilege expansion/external services, weakening security guarantees,
destructive migration semantics, all production deployment/credentials/data/
activation. Already authorized dedicated management profile and durable approval
binding are not re-requested; their narrow implementation is delegated.

Previous loops conflated accepted source bytes with permanent source immutability,
and requested separate authority for routine internal integration. Historical
reports are retained, not retroactively called incorrect executions. The new
delegation applies prospectively and does not erase their before-hash evidence.

## Evidence and validation

Report source implementation, offline tests, actual integration/security tests,
operational readiness and production authorization separately. Passing development
SQL tests is not formal S08 acceptance or Gate A clearance. Failed runs remain.
Approval records and canonical security Audit are distinct responsibilities;
logging is not security evidence. A01–A55 promotion requires its own authority.

## Lab boundary

Only a newly created positively verified disposable task-owned lab may be changed.
Check labels, unique container/volume, numeric-loopback port, image/version,
database marker, role and migration ledger before writes. Reset/teardown requires
reverification of ownership and exact targets. Never touch retained FP004/Slice
targets, unrelated containers/volumes, customer data or production endpoints.
No shared-infrastructure reconfiguration, no broad Docker prune.

## Current execution responsibility

The latest Owner instruction supersedes earlier lab-execution authority for the
agent: source analysis/implementation/tests/docs/scripts only. The Owner executes
ALL Docker/PostgreSQL/migrations/tests/builds/dependency operations. Read-only Git,
source and checksum inspection are permitted. Prepared scripts are not evidence
of execution; every new validation artifact stays PENDING_OWNER_EXECUTION until
actual Owner results are reviewed. No source handoff grants production authority.
