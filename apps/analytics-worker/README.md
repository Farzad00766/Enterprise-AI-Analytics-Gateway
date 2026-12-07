# Analytics Worker

## Purpose and responsibilities

Isolated analytical and pipeline job execution host. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: pipeline-engine, analytics-sdk, execution and result ports. Forbidden: operational actions and unrestricted plugin imports. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

src/eaag_analytics_worker/{host,nodes,adapters}. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

P0 basic analytical nodes. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/05-subsystems/pipeline-engine.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
