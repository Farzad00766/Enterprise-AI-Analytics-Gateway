# Isolated PostgreSQL persistence adapters

Slice 04.1 adds proposed SERIALIZABLE coordination, narrow authoritative projections and
fixed actual bootstrap grant participation on one connection. New s041_001/s041_002
migrations are unverified pending [user execution](../../docs/13-development/slice-04-1-execution-handoff.md).
Do not rerun older broad-grant provisioning after installing the new capability restrictions.

Slice 04 adds Organization-owned membership repositories and Governance-owned role/
assignment repositories with an explicit same-database organization-locked coordinator.
No private Identity table reads; eligibility is a supplied port. Candidate migrations
s04_001/s04_002 and restricted access-role/test-audit provisioning are separate.

Slice 03 adds the platform-owned `identity` adapter and incremental `s03_001` candidate,
with a separate restricted identity login. It does not read organization-context tables.
Synthetic audit/grant support is separate test provisioning, not production Audit/Governance.
See [identity test limits](../../docs/08-security/isolated-identity-slice03.md).

Organization Management owns these SQLAlchemy Core adapters. Public entry points are
`configuration.TestDatabase`, `unit_of_work.PostgresUnitOfWork` and its factory.
Domain repository protocols remain unchanged; no SQLAlchemy types enter application ports.
Dependencies: domain public facade, application scope/UoW contracts, SQLAlchemy and Psycopg.
Forbidden: hosts, other bounded-context tables, security provider implementations.

This is a candidate persistence spike, not production persistence. Ordinary `commit()`
and security-effect registration fail closed: authoritative identity/admin/audit storage
is absent. Only the explicit `commit_persistence_for_test()` permits synthetic adapter
tests to persist. No CreationService is wired to it. Do not use it as an authorization layer.
See [setup and threat model](../../infrastructure/database/testing/README.md) and
[Slice 02 report](../../docs/13-development/phase-01-slice-02-report.md).
