# Policies

Phase 0.1 fixtures include ten realistic policy definitions, typed expression, PDP Request/Response/Obligation, explicit platform management request and malformed cases. [Scenario assertions](scenarios.json) pair each definition with positive/negative runtime expectations; no PDP has executed them. Conditions use trusted subject/resource/context attributes; only row-filter obligations may reference data columns. Organization override is organization-owned, not a workspace grant. Refer to the [authoritative DSL](../../docs/06-contracts/policy-dsl.md) and [schema map](../schema-map.json).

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
