# Pipeline

## Purpose and responsibilities

Own the typed analytical DAG draft with eleven closed P0 node variants. No arbitrary code, HTTP or shell node is allowed. Schema validation cannot prove acyclicity, edge existence, port compatibility or source authority; the pipeline validator must do so before any read.

Draft versioned machine-readable analytical contracts. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: JSON Schema 2020-12 local references. Forbidden: runtime code, credentials or undocumented compatibility promises. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

strict *.schema.json plus schema-specific examples. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

Draft only; structural validation is not authorization. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/06-contracts/contract-conventions.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
