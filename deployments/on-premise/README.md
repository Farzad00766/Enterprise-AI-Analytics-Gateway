# On Premise

## Purpose and responsibilities

Environment-specific packaging and operational runbooks. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: versioned infrastructure definitions and approved artifacts. Forbidden: embedded secrets and untested deployment claims. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

inventory, config validation, installation, upgrade and rollback runbooks. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

On-premise P0; air-gap target validated separately; cloud future. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/03-architecture/deployment-architecture.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
