# Dependency Rules

Status: draft engineering specification; no production implementation exists.

## Allowed dependency graph

Host/transport/infrastructure adapter → application facade/ports → domain. Pure domain depends only on standard types and explicitly owned value contracts. Contracts contain data definitions, not domain behavior. Engine-specific translation lives in adapters; logical analytical representation is product-owned. SDKs expose limited contracts, not application internals.

## Forbidden edges

Domain → FastAPI/SQLAlchemy/Celery/MCP/LLM/DuckDB/Polars/Ibis; package → application host; UI → database/secrets/broker; one context → another context's repository/tables; plugin → raw source credentials or unrestricted host APIs. Resolve legitimate cross-context needs through owning facades and immutable IDs/revisions.

## Enforcement plan

Add import-boundary/static tests with the first source packages, integration tests for repository scope and architectural review for new edges. No source modules currently exist, so no import-boundary test pass is claimed. Shared deployment does not authorize shared model access.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
