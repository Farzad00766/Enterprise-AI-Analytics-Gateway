# Dependency Rules

Status: draft engineering specification; no production implementation exists.

## Allowed dependency graph

Host/transport/infrastructure adapter → application facade/ports → domain. Pure domain depends only on standard types and explicitly owned value contracts. Contracts contain data definitions, not domain behavior. Engine-specific translation lives in adapters; logical analytical representation is product-owned. SDKs expose limited contracts, not application internals.

## Forbidden edges

Domain → FastAPI/SQLAlchemy/Celery/MCP/LLM/DuckDB/Polars/Ibis; package → application host; UI → database/secrets/broker; one context → another context's repository/tables; plugin → raw source credentials or unrestricted host APIs. Resolve legitimate cross-context needs through owning facades and immutable IDs/revisions.

## Enforcement plan

Slice 04.1 orchestration may import only public context facades, `ports` and minimal owned
`eligibility` contracts. Infrastructure wires participants on one physical connection;
application contracts never expose SQLAlchemy/driver handles. Proposed narrow database
capabilities: [ADR-060](../adr/ADR-060-local-security-transaction-participants.md).

Actual-source import-boundary tests now cover domain, application, persistence and host.
The persistence adapter may use SQLAlchemy/Psycopg, domain public interfaces and application
Organization Management ports only; core layers cannot import it. Only the explicit
PostgreSQL test host composes it. Migration tooling is separate from ordinary imports.
Shared deployment does not authorize shared model access. PostgreSQL integration evidence
remains pending; static checks are not a security sandbox.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
