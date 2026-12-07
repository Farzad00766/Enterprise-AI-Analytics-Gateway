# Definition Of Ready

Status: draft engineering specification; no production implementation exists.

## Entry criteria

A backlog item has an owning context, priority/phase, stable requirement and acceptance references, reviewed input/output/error contracts, dependency readiness, threat/tenant analysis, test fixtures and unresolved issue disposition. Dependency acquisition or infrastructure provisioning has explicit approval.

If the work depends on a proposed ADR refinement, specify whether review is needed before coding. Refuse ambiguous source-write, export, AI exposure or plugin capability requests until authority and boundary are clear. A plan alone is not implementation readiness.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

Evaluate the requested slice using [phase readiness gates](readiness-gates.md), contract fragments and the owning task acceptance. Phase 1 analytical dependencies are interfaces only. Identify whether the task processes real credentials, enables protected effects or merely implements isolated domain code; apply the corresponding VAL-006/013/016/017 blockers rather than universal future-platform prerequisites.
