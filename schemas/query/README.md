# Query

## Purpose and responsibilities

Own the semantic request and immutable execution-job drafts. This directory does not authorize direct SQL or validate SQL safety; dialect AST and policy enforcement belong to query adapters. Jobs carry identity references and limits, never source credentials.

Draft versioned machine-readable analytical contracts. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: JSON Schema 2020-12 local references. Forbidden: runtime code, credentials or undocumented compatibility promises. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

strict *.schema.json plus schema-specific examples. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

Draft only; structural validation is not authorization. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/06-contracts/contract-conventions.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
