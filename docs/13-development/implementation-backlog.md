# Implementation Backlog

Status: draft engineering specification; no production implementation exists.

## Implementation backlog

Status: not started except phase-0 artifact generation; foundation review remains pending.

| Item | Phase/priority | Owning contexts | Deliverable and task slice | Prerequisite | Acceptance |
|---|---|---|---|---|---|
| BL-000 | Phase 0 / P0 | Owners in [context inventory](../04-domain/bounded-contexts.md) | Review foundation; resolve blocking assumptions; validate links/schemas/fixtures | None; inspect and preserve existing files | Architecture and draft contract review complete; no production implementation |
| BL-001 | Phase 1 / P0 | Owners in [context inventory](../04-domain/bounded-contexts.md) | Implement scoped aggregates/repositories; bootstrap; service identities; policy evaluator; RLS; secret broker; audit outbox | Phase 0 reviewed; VAL-006/013/016/017 disposition | Authenticated fixture isolates two tenants; policy outages and secret canaries deny/leak nothing |
| BL-002 | Phase 2 / P0 | Owners in [context inventory](../04-domain/bounded-contexts.md) | Implement read-only sessions, capability tests, explicit discovery and schema drift observations | Phase 1 identity/policy/secrets/audit; VAL-004 | Each adapter passes allowed metadata/read and denied sampling/write/SSRF tests |
| BL-003 | Phase 3 / P0 | Owners in [context inventory](../04-domain/bounded-contexts.md) | Implement three model levels, join/grain checks, shared refs, formulas and typed UI mapping | Phase 2 catalogue references; reviewed DSL and revision mechanics | Visual model/metric predicts known synthetic aggregates and rejects invalid revisions/grain |
| BL-004 | Phase 4 / P0 | Owners in [context inventory](../04-domain/bounded-contexts.md) | Implement execution stages, native adapter, leases, limits/cancel, output masks, quality and result envelope | Phase 3 semantic/metric types; VAL-004/005/006/009 | Semantic/SQL results match fixtures, unsafe SQL denied, cross-tenant/cache/revocation tests pass |
| BL-005 | Phase 5 / P0 | Owners in [context inventory](../04-domain/bounded-contexts.md) | Implement source-to-tool publication, filtered discovery, invocation and selected SDK adapter; no Oracle-specific core | Phase 4 governed execution/results; VAL-003 | Generic external client invokes authorized tool; hidden/revoked tools stay unavailable; Oracle AI absent works |
| BL-006 | Phase 6 / P0 | Owners in [context inventory](../04-domain/bounded-contexts.md) | Implement cycles/ports/types, safe scheduling, eleven P0 nodes, cancellation and publication | Phase 4 typed datasets/runtime; Phase 5 for pipeline-to-tool publication | Visual DAG runs with exact revision; invalid cycles/types/actions and unauthorized intermediates denied |
| BL-007 | Phase 7 / P0 | Owners in [context inventory](../04-domain/bounded-contexts.md) | Implement scoped retention/context, one validated provider adapter, prompt defenses and evidence UI | Phase 5 governed tools and Phase 6 pipeline tools; exposure/provider security review | Assistant cannot exceed caller; calculations cite core results; provider-off analytics still works |
| BL-008 | Phase 8 / P0 with explicitly separated P1 additions | Owners in [context inventory](../04-domain/bounded-contexts.md) | Complete basic result UX; split P1 backlog for dashboard, tested BI adapter and optional schedules | Phase 4 results; Phases 6/7 experience integration | P0 table/chart/provenance journey complete without P1 enhancements |
| BL-009 | Phase 9 / P0 | Owners in [context inventory](../04-domain/bounded-contexts.md) | Rehearse install/upgrade/restore, verify offline targets, run denial/load tests and triage release blockers | All P0 paths integrated; licensing/compatibility/SLO/recovery issues resolved or gated | All P0 acceptance assertions and operator-approved non-functional gates have actual evidence |

## Follow-on items (not P0 gates)

- BL-101 / P1: validated BI adapter, dashboard builder and scheduled execution; depend on result/output policy and execution identity.
- BL-102 / P1: basic statistics/forecasting, configuration import/export, lineage visualization, intelligent suggestions, additional connectors and managed materialization; each needs reviewed schema/security fixtures.
- BL-201 / P2: advanced ML/continuous monitoring, private marketplace, industry packs, distributed planes/engines and advanced BI/AI/governance; depend on approved extension/runtime boundaries.

Before coding split each phase epic into context-owned vertical slices satisfying [definition of ready](definition-of-ready.md), with explicit FR-/AC- references from [traceability](../02-requirements/requirements-traceability.md). Do not implement an epic wholesale without the user's requested phase.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

The Phase 1 epic is decomposed into [P1-001 through P1-018](phase-01-backlog.md). Do not implement analytical engines, MCP/AI/BI or P1 package export as part of this phase. Audit/secret/policy test ports precede protected API enablement.
