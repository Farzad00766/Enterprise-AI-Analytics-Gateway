# Feature Priorities

Status: draft engineering specification; no production implementation exists.

## Authoritative prioritization

Use [scope](mvp-scope.md). P0 means a basic complete governed experience, not every target feature in a subsystem. PostgreSQL/SQL Server/Oracle are initial P0 source priorities; MySQL/MariaDB/files P1; MongoDB/REST data APIs/ClickHouse P2. Connector ordering is preliminary, not a core architecture restriction.

Configuration schemas and revision foundations are P0 engineering contracts; running import/export is P1. Pipeline Chart/basic result visualization is P0; dashboard builder is P1. Optional assistant/provider integration is P0 capability but never a mandatory runtime dependency. Scheduler directory is architecture scaffolding only until P1.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

[Machine-checkable priority baseline](priority-baseline.json) preserves the existing eleven explicit P1/P2 resolutions. [Hardening audit](../13-development/architecture-hardening-audit.md) found no confirmed scope contradiction requiring expansion. Schema support for time-aware metrics, BI/dashboards/monitoring or import/export does not make their execution a P0/Phase 1 prerequisite.
