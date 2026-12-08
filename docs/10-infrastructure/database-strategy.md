# Database Strategy

Status: draft engineering specification; no production implementation exists.

## Authority and ownership

An isolated Slice 02 candidate is now implemented for Organization/Workspace only;
[test instructions and RLS limitations](../../infrastructure/database/testing/README.md)
distinguish application authorization from transaction-local database filtering.
Real PostgreSQL integration results remain pending user execution; no production
physical schema, role plan or deployment approval is asserted.

Use one dedicated PostgreSQL instance per initial enterprise deployment. Context-owned schemas/tables and repository interfaces prevent unrestricted shared-domain access. Organization/workspace keys and database-level isolation complement app checks. Separate runtime/application/migration/audit roles; no superuser or RLS-bypass role for requests.

Migrations are context-owned, ordered, transactional where supported and tested with pooled tenant-context reset. Back up metadata and revision dependencies consistently. Physical partitioning, connection sizing and dedicated tenant databases are future validated choices, not assumed P0 designs.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
