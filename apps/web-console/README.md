# Web Console

## Purpose and responsibilities

Browser UI for governed analytical authoring and exploration. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: shared-ui and versioned REST contracts. Forbidden: database, broker, secret provider and domain internals. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

src/features/<context>, src/api, src/components; TypeScript/React baseline. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

P0 basic studios; BI/dashboard enhancements P1. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/09-frontend/frontend-architecture.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
