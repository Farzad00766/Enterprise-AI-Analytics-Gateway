# ADR-045: Resource Package Architecture

- **ID:** ADR-045
- **Title:** Resource Package Architecture
- **Status:** Proposed

## Context

Enterprise AI Analytics Gateway is an independent, governed analytical platform. This decision addresses resource package architecture without extending the analytics-only boundary or assuming unverified infrastructure behavior.

## Problem statement

How should resource package architecture preserve explicit ownership, deployability and authorization while avoiding blind bulk insertion of exported rows?

## Decision

Propose versioned manifests with dependency graph, reference mapping, conflict preview and staged authorized import.
The direction is requested, but these detailed mechanics require review before schema/database implementation. Mandatory uniform lifecycle and mandatory human approval are explicitly rejected.

## Considered alternatives

- Blind bulk insertion of exported rows: rejected because it conflicts with the stated product constraint or increases coupling.
- Defer the boundary until implementation: rejected because contracts and security reviews need a stable owner now.

## Decision rationale

Import needs atomicity boundaries and policy-safe conflict handling. The specification linked below defines responsibilities and reviewable acceptance evidence.

## Positive consequences

- Explicit contracts make resource package architecture independently reviewable.
- Ownership and execution authority remain traceable across REST, MCP, UI and optional assistants.

## Negative consequences

- Requires contract, migration and negative-test maintenance rather than relying on framework defaults.
- Adds review work at integration boundaries; not all target capabilities ship in P0.

## Implementation constraints

Follow the owning context's ports and transaction boundaries. No production code is authorized by this ADR alone. Use immutable executable revision references where applicable, do not access another context's tables, and resolve technology PoCs before selecting adapters.

## Security implications

Recheck tenant, resource, source and output authorization when authority crosses a process or protocol. A reference, publication, shared definition or tool manifest cannot grant extra privileges. Fail closed if policy obligations cannot be enforced.

## MVP impact

P0 uses the minimum form necessary for the Balanced MVP; advanced algorithms, federation across engines, lineage visualization, import/export and BI features remain P1/P2 as scoped.

## Related ADRs

[ADR-001](ADR-001-standalone-product.md), [ADR-014](ADR-014-analytics-only-product-boundary.md), [ADR-020](ADR-020-central-policy-engine.md), [ADR-044](ADR-044-configuration-as-code.md), [ADR-059](ADR-059-balanced-mvp-strategy.md).

## Related technical specifications

- [Authoritative specification](../06-contracts/resource-package-schema.md)
- [P0 acceptance](../12-mvp/mvp-acceptance-criteria.md)

## Open issues

Review adapter-specific behavior and acceptance evidence in the [technical validation register](../13-development/open-issues-and-validation.md). Snapshot triggers, concurrency and domain-specific publication semantics remain proposed.
