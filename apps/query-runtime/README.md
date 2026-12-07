# Query Runtime

## Purpose and responsibilities

Isolated query planning and execution host. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: query-engine, execution-engine, policy and result ports. Forbidden: control-plane ORM state and unrestricted source credentials. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

src/eaag_query_runtime/{host,adapters,enforcement}. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

P0 single data plane. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/05-subsystems/execution-runtime.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
