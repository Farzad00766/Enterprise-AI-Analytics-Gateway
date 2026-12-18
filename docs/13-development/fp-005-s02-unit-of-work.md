# FP005-S02 — private SQL unit-of-work boundary

Status: **SOURCE_CANDIDATE_PENDING_OWNER_LOCAL_VALIDATION**.
Overall FP-005: **EAAG-FP-005_IN_PROGRESS**. Gate A BLOCKED; Production
DISABLED; FP006 NOT_STARTED. No Owner engineering acceptance or publication.

## Reuse and scope

The source increment uses the canonical `UnitOfWork`, `OrganizationScope`,
`OrganizationRepository` and `WorkspaceRepository` contracts, the S01
`BorrowedResourceTransaction` and resource adapters, `database_call`, and
`FP005TargetVerifier`. ADR-007, FP005-D01–D10 and FP005-SEC-01 remain unchanged.
The accepted Slice02 and FP004 transaction, identity and Audit code is not
modified. No additional database role, grant, migration, table, RLS rule,
Audit event schema, domain model, dependency or runtime composition is added.

The private `FP005ResourceUnitOfWork` owns one root transaction on a clean
connection supplied by its future composition; that composition retains
connection lifetime and cleanup responsibility. The class never creates an
engine, opens a new connection or silently falls back to Memory. It checks the
numeric-loopback endpoint, rejects a closed/invalidated connection, an existing
or nested transaction, and DBAPI autocommit. The existing positive verifier
must pass on the same root before transaction-local scope binding or resource
SQL. Scope is a selector, not a grant. The resource adapters share one
borrowed participant and the same root/driver identity. Their failure latch
also poisons the owning unit, including when a caller catches the exception.

The unit is single-use. Its resource access is unavailable outside a live,
non-poisoned root. An exit or explicit rollback rolls back only its own root;
rollback failure invalidates the connection. Unexpected external root
replacement is a contract error; the composition must discard the handle.
No physical or test-only commit method is exposed. `commit()` and unimplemented
SEC01/Audit registration raise, irreversibly mark the unit rollback-only, and
cannot be mistaken for successful staging. Even clean exit rolls back.

This is a bounded transaction source increment, not a working ManagementStore.
Actual FP005 runtime must unify Identity, Policy, organization, workspace,
SEC01 and canonical Audit under one verified physical transaction. It must not
nest this new root inside the already active accepted Identity transaction or
create another connection for any participant. The existing platform identity
lock, concurrency and administrator-continuity requirements must be retained.
The shared root/scoped participant composition, SEC01 registration, actual
canonical Audit and successful atomic commit are not yet implemented. There
is no production authority, no complete A25/A35/A36 and no SQL parity proof.

## Explicitly preserved activation gate

The existing verifier still requires `fp005_001` and the not-yet-available
management capability. S01 added the **source** revision `fp005_002`, without
runtime grants. S02 deliberately preserves the verifier and old harness;
its normal real entry cannot work with the new revision. Do not weaken or
mock verification in operational code to make it work. Final capability
and revision verification must be reviewed with S03–S06 before activation.
The same caveat applies to existing managed-lifecycle and coordination SQL
guards. No bypass, direct tenant-table grants or successful commit is allowed.
Do not run the provisioning harness, Alembic, Docker or any real database
operation as part of this source increment.

## Actual extracted-source validation

The original export archive was checked against its SHA256 and all 186
exported file bindings. The S01 implementation archive and corrected test
bytes were checked. Reconstructing the S01 manifest and its narrow import
correction reproduced both Owner-reported checkpoint SHA256 values exactly.

A separate Linux source copy used Python 3.13.5, SQLAlchemy 2.0.50 and pytest
9.0.2, not the Owner's pinned Python 3.12.10/SQLAlchemy 2.0.41/pytest 8.4.2:

- Targeted S02 tests: **23 PASS**, exit 0.
- FP005 suite: **92 PASS**, including the 23 S02 and 69 earlier tests;
  pytest additionally reported 8 successful subtests, not counted as new tests.
- Architecture: **117 modules, zero violations**, exit 0.
- Initial test-fixture errors (missing mock engine attribute and missing
  required OrganizationSettings constructor arguments) were corrected before
  the final runs. They were test construction failures, not SQL evidence.
- Ruff is unavailable in this extracted environment. Run it on the Owner
  toolchain. Full parity, Foundation and the complete repository cannot be
  revalidated from the selected export; the schema assets are not included.
- All S02 transaction tests use synthetic connection/driver/transaction
  responses. Even the real verifier-code negative test uses synthetic rows.
  No actual PostgreSQL connection, SQL statement, privilege, transaction,
  migration, capacity, restart or durability was tested here.

Do not add these counts to earlier overlapping results. The existing
A01–A55 evidence matrix is byte-preserved. This increment promotes no blocked
criterion to PASS. The Owner must rerun targeted lint, regression and parity
on the complete local repository and verify all preservation bindings.
