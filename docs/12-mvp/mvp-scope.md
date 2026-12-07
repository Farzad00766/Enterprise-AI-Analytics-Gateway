# Mvp Scope

Status: draft engineering specification; no production implementation exists.

## P0 release boundary

- Organization/workspace and memberships: requirements IDENT ORG WORK.
- Central authorization, isolation, secrets and audit: requirements POLICY AUDIT.
- SQL connection framework and three initial database connectors: requirements CONN DISC CAT.
- Visual semantic models and business metrics: requirements SEM METRIC.
- Semantic query, governed direct SQL and Query Workbench: requirements QUERY QWB EXEC.
- Visual basic pipelines and isolated execution: requirements PIPELINE PSTUDIO ANALYTICS.
- Dynamic tools, no-code publication and logical MCP endpoints: requirements TOOL REG MCP.
- Basic assistant, provider port and governed conversations: requirements ASSIST LLM.
- REST, structured results, tables/charts and provenance: requirements RESULT TRUST UX.
- Revisions and independent on-premise deployment: requirements CONFIG DEPLOY.

Authentication, application/database isolation, secret management, mandatory policy checks, resource ownership, immutable executable revisions, audit and quotas are non-optional. Initial connectors are PostgreSQL, Microsoft SQL Server and Oracle Database, subject to per-dialect PoCs; priorities are preliminary, but removing a planned P0 connector requires explicit scope review.

## P1 enhancements

Basic BI connectors, dashboard builder, scheduled execution, basic statistics/forecasting, configuration import/export, lineage visualization, intelligent semantic suggestions, MySQL/MariaDB/CSV/Excel/Parquet and basic materialization. None becomes an implicit P0 requirement.

## P2 target

Advanced ML/statistics, continuous anomaly monitoring, private marketplace, industry packs, distributed planes/processing, advanced BI/assistants/governance. [ADR-059](../adr/ADR-059-balanced-mvp-strategy.md) establishes the Balanced MVP direction.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
