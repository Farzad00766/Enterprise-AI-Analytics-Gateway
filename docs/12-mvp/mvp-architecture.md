# Mvp Architecture

Status: draft engineering specification; no production implementation exists.

## Minimal complete topology

One modular control-plane deployment, protocol adapter hosts, one data plane with isolated query/analytics/background workers and restricted extension boundary. Dedicated PostgreSQL operational authority; other adapters selected only after necessary PoCs. Scheduler, BI extractors and distributed planes are not P0 runtime prerequisites.

Use native pushdown first, product-owned semantic/logical representations, basic typed DAG nodes and a common result envelope. Runtime/output enforcement and source read-only credentials are required even in local evaluation. See [architecture overview](../03-architecture/architecture-overview.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
