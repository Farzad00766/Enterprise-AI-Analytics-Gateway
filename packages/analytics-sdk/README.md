# Analytics SDK

## Purpose and responsibilities

Typed algorithm and pipeline-node authoring interfaces. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: contracts and limited analytical capability handles. Forbidden: framework/ORM/engine/provider imports in pure models; application internals from other contexts. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

src/eaag_analytics_sdk/ with explicit public ports; shared-ui uses src/components and tokens. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

P0 specification only; adapter libraries remain provisional. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/06-contracts/analytical-node-contract.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
