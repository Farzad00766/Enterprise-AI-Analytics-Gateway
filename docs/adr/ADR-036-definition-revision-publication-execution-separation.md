# ADR-036: Definition Revision Publication Execution Separation

- **ID:** ADR-036
- **Title:** Definition Revision Publication Execution Separation
- **Status:** Accepted

## Context

Enterprise AI Analytics Gateway is an independent, governed analytical platform. This decision addresses definition revision publication execution separation without extending the analytics-only boundary or assuming unverified infrastructure behavior.

## Problem statement

How should definition revision publication execution separation preserve explicit ownership, deployability and authorization while avoiding execute mutable draft state by resource id alone?

## Decision

Model editable definition, immutable revision, publication binding and execution identity separately.
The architectural separation is explicitly accepted in Phase 0.1. Revision triggers, publication transactions and storage mechanics remain proposed refinements. Not every resource needs publication or execution records, and resources need not share lifecycle states or persistence tables. Mandatory uniform lifecycle and mandatory human approval remain explicitly rejected.

## Considered alternatives

- Execute mutable draft state by resource ID alone: rejected because it conflicts with the stated product constraint or increases coupling.
- Defer the boundary until implementation: rejected because contracts and security reviews need a stable owner now.

## Decision rationale

Reproducibility requires pinned executable inputs. The specification linked below defines responsibilities and reviewable acceptance evidence.

## Positive consequences

- Explicit contracts make definition revision publication execution separation independently reviewable.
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

[ADR-001](ADR-001-standalone-product.md), [ADR-014](ADR-014-analytics-only-product-boundary.md), [ADR-020](ADR-020-central-policy-engine.md), [ADR-035](ADR-035-resource-ownership-model.md), [ADR-059](ADR-059-balanced-mvp-strategy.md).

## Related technical specifications

- [Authoritative specification](../04-domain/resource-model.md)
- [P0 acceptance](../12-mvp/mvp-acceptance-criteria.md)

## Open issues

Review adapter-specific behavior and acceptance evidence in the [technical validation register](../13-development/open-issues-and-validation.md). Snapshot triggers, concurrency and domain-specific publication semantics remain proposed under VAL-015. This acceptance does not promote ADR-037/038/041/045 implementation mechanics. See the [reconciliation report](../13-development/adr-reconciliation.md).
