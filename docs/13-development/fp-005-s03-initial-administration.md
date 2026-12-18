# FP005-S03 — private SEC-01 initial administration source candidate

Status: source candidate pending Owner local validation. Overall FP-005 remains IN_PROGRESS.

The approved SEC-01 workflow is bounded to explicit operator approval of an active
human initial administrator, a new organization and its new default workspace.
The existing platform grant remains organization.create only. The new roles use
exactly the existing Memory FP005 management permission sets (seven organization
permissions and four independent workspace permissions). There is no general
membership/role administration, implicit administrator or workspace inheritance.

`InitialAdministrationStager` reuses `InitialAdministrationCoordinator`, canonical
candidate assembly and the existing management Policy contract. It requires the
owning current actor authority port and canonical Audit port, without defaults.
It checks the existing platform create permission, active actor and selected
subject, explicit operator approval, settings compatibility, then evaluates both
exact-scope candidate sets built from persisted readback. Denials and unavailable
Audit latch the borrowed root. No participant can commit.

`FP005InitialAdministrationStorage.from_unit` uses S02's existing borrowed
transaction. It stages new resources through S01 repositories, exact membership
and fixed-permission role/assignment inserts, then reads back and validates every
expected binding. It is not a grant-to-existing-resource operation. The storage
adapter itself is not a Policy enforcement boundary and must not be exposed.
The new migration fp005_003 adds the ten missing catalogue entries (workspace.create
already exists) and four private SECURITY INVOKER functions. PUBLIC and the runtime
role are explicitly denied EXECUTE; no table access, role membership, RLS or
runtime privilege is expanded. The SQL wrapper requires a dedicated target,
explicit migration authority, exact predecessor and reviewed SQL digest.

## Remaining integration gates

S04 must supply current session-bound SQL actor/Platform facts, authoritative
operator approval wiring and scoped discovery, including concurrent revocation
protection. S05 must stage the real canonical mandatory Audit on the identical
physical root. S06 must reuse canonical creation contracts without duplicating
resource INSERTs, resolve final bounded capability ownership, revalidate the
transaction and target, and review the operational commit boundary. S07 must
wire the forward migration chain into the Owner-operated harness. The existing
S02 commit and target verification remain fail-closed. No migration or PostgreSQL
execution is authorized by this source increment. Actual SQL syntax/constraints,
RLS/privileges, isolation, atomic rollback, capacity and durability remain to be
validated in the dedicated target. The test doubles are not runtime authority.

Development evidence: Python 3.13 extracted-source tests; 45 targeted cases and
137 FP005 cases (the 45 are included), 119 modules, zero architecture violations.
Ruff is unavailable in the preparation environment; Owner Ruff 0.12.0 pre-apply
quality gate is mandatory, including import-only normalization if needed.
Parity requires original schema and examples absent from this export. The Owner
must execute the full local validation with Python 3.12.10 before slice closure.
A01–A55 matrix unchanged. FP-006 NOT_STARTED; Gate A BLOCKED; Production DISABLED.
