# Slice 04.1 coordination refinement

Status: **Proposed mechanics; integration validation pending**. Not production approval.
Owners: Identity (principal/session/bootstrap), Organization Management (scope/membership),
Governance (coverage/roles/grants); coordination owns transaction lifetime only.
Requirements: AC-FOUNDATION-002, FR-FOUNDATION-002/003, FR-BOOTSTRAP-001,
FR-AUDITINTENT-001. VAL-006/013/016/017 remain open.

## Alternatives and selected isolated candidate

Separate commits/compensation cannot enforce first/last-administrator atomicity. A shared
owner login or unrestricted SET ROLE would destroy least privilege. Instead use one physical
SQLAlchemy Connection/transaction with owned repository participants, a new restricted
coordination login for tenant operations, and narrowly granted static SECURITY DEFINER
capabilities for Identity eligibility/disablement. Bootstrap keeps the existing Identity
login; its only Governance capability creates the fixed candidate initial platform grant.
No distributed transaction framework, network call or new dependency is required.

Capability owners are separate NOLOGIN/non-BYPASSRLS roles, not runtime memberships.
Fixed `pg_catalog` search paths, schema-qualified static SQL, revoked PUBLIC execution,
explicit grants, column-limited Identity access and explicit capability-owner read RLS
policies are required. Runtime has no credential-table access via these capabilities.
Capabilities do NOT enforce final policy; compromised trusted runtime remains a threat.
Offline provisioning uses the existing verified migration role and test-only grants.

## Synchronization and phantom protection

Existing bootstrap lock: transaction advisory integer 310016. Existing organization lock:
`hashtextextended(organizationId,404)`. New disablement uses principal key namespace 405,
then all affected organization keys sorted lexically; bootstrap never acquires tenant locks.
Normal access mutations take one organization lock and never a principal lock. There is
no reverse principal/organization order and no new global lock for tenant mutations.
Hash collisions may increase contention, never grant access. Five-second lock timeout,
serialization failure/deadlock/cancellation => rollback and sanitized error, no auto retry.

**Locks alone do not protect discovery phantoms.** The new coordinated path additionally
requires PostgreSQL SERIALIZABLE. Disablement reads *all* membership organizations, not
only currently enrolled/admin ones, through a Governance-owned narrow capability. Access
creation/enrollment reads authoritative principal eligibility in the same transaction.
An overlapping new membership/enrollment and disablement create SSI read/write dependencies;
one must abort if their serial order would violate eligibility/coverage. This is a proposed
guarantee requiring the supplied real race tests, not proven by unit tests or schema presence.
Database guards reject old fixture writers for coordinated coverage and reject standalone
Identity disablement for managed subjects. Ordinary synthetic fixtures remain separate.

Only explicitly coordinated enrollment opts an organization into this integration path.
Legacy coverage is NOT silently upgraded to authoritative security. Organization suspension/
reactivation of enrolled organizations remains blocked: retention-of-coverage semantics
are unresolved. Workspace-specific administrative coverage is not invented.

## Bootstrap candidate

Explicit platform tables (not nullable tenant rows), immutable fixed candidate Role with
only `organization.create`, singleton initial RoleAssignment. Identity owns credential/
capability checks; Governance owns grant creation. Grant participation has no commit method.
The existing state machine consumes the capability, creates principal/credential, stages
actual grant, completes installation and stages synthetic audit on the same connection.
Deferred integrity guards require matching initialized installation and actual grant at
commit. Explicit synthetic operator approval is required at redemption as well as arming.
The old synthetic bootstrap path is preserved, not reinterpreted as a production entitlement.

## Validation and release

User runs Docker/provisioning/PostgreSQL tests per the execution handoff. Until then all
new SQL privileges, migrations, SSI races and actual bootstrap atomicity are **unverified**.
Existing 243-test baseline was executed before that handoff. No new DB test may be reported
passed without the user's result evidence. Production and P1-009/010 remain disabled.
