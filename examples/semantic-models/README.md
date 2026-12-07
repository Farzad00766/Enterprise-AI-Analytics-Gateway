# Semantic Models

## Purpose and responsibilities

Synthetic reference configurations and fixtures. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: local schemas and documented resource references. Forbidden: real credentials, production URLs or business records. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

JSON fixtures with explicit schema mapping; sample-data is synthetic only. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

Design examples, not runnable product configuration. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/06-contracts/resource-schema.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
