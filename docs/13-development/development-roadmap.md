# Development Roadmap

Status: draft engineering specification; no production implementation exists.

**Phase 01 checkpoint.** Slice 07.2 has bounded engineering acceptance through
Slice 07.2.7 Candidate02. Publication is pending independent review. Gate A
remains Blocked and Production Runtime remains Disabled.
[Decision and evidence](slice-07-2-final-engineering-acceptance.md)

## Dependency-ordered phases

No delivery dates, staffing, effort or budget is assumed. P0 must be reviewed before implementation; P1 additions remain independent optional backlog.

## Phase 0 — Engineering Foundation

**Objective:** Repository, documentation, ADRs, contracts, tooling and PoC plans.

**Prerequisites / dependencies:** None; inspect and preserve existing files.

**Deliverables:** Repository, documentation, ADRs, contracts, tooling and PoC plans.

**Implementation tasks:** Review foundation; resolve blocking assumptions; validate links/schemas/fixtures.

**Acceptance criteria:** Architecture and draft contract review complete; no production implementation.

**Technical risks:** Unreviewed refinements can become accidental design commitments.

## Phase 1 — Platform Foundation

**Objective:** Organization/workspace/identity, authorization, policy ports, secrets, ownership, isolation and audit.

**Prerequisites / dependencies:** Phase 0 reviewed; VAL-006/013/016/017 disposition.

**Deliverables:** Organization/workspace/identity, authorization, policy ports, secrets, ownership, isolation and audit.

**Implementation tasks:** Implement scoped aggregates/repositories; bootstrap; service identities; policy evaluator; RLS; secret broker; audit outbox.

**Acceptance criteria:** Authenticated fixture isolates two tenants; policy outages and secret canaries deny/leak nothing.

**Technical risks:** Identity bootstrap, self-escalation, RLS pooling and audit durability.

## Phase 2 — Data Connectivity

**Objective:** Connector contracts, connection management, PostgreSQL and metadata catalog then initial SQL Server/Oracle adapters.

**Prerequisites / dependencies:** Phase 1 identity/policy/secrets/audit; VAL-004.

**Deliverables:** Connector contracts, connection management, PostgreSQL and metadata catalog then initial SQL Server/Oracle adapters.

**Implementation tasks:** Implement read-only sessions, capability tests, explicit discovery and schema drift observations.

**Acceptance criteria:** Each adapter passes allowed metadata/read and denied sampling/write/SSRF tests.

**Technical risks:** Driver licensing, dialect functions and unsafe connection options.

## Phase 3 — Semantic Intelligence

**Objective:** Semantic domain/DSL, validation, metric engine and visual modeling UI.

**Prerequisites / dependencies:** Phase 2 catalogue references; reviewed DSL and revision mechanics.

**Deliverables:** Semantic domain/DSL, validation, metric engine and visual modeling UI.

**Implementation tasks:** Implement three model levels, join/grain checks, shared refs, formulas and typed UI mapping.

**Acceptance criteria:** Visual model/metric predicts known synthetic aggregates and rejects invalid revisions/grain.

**Technical risks:** Ambiguous joins, aggregation correctness and reference drift.

## Phase 4 — Query and Execution

**Objective:** Query DSL/compiler, logical representation, governed SQL, routing, isolation, results and workbench.

**Prerequisites / dependencies:** Phase 3 semantic/metric types; VAL-004/005/006/009.

**Deliverables:** Query DSL/compiler, logical representation, governed SQL, routing, isolation, results and workbench.

**Implementation tasks:** Implement execution stages, native adapter, leases, limits/cancel, output masks, quality and result envelope.

**Acceptance criteria:** Semantic/SQL results match fixtures, unsafe SQL denied, cross-tenant/cache/revocation tests pass.

**Technical risks:** Unenforceable SQL rewrites, resource exhaustion and stale results.

## Phase 5 — MCP and External Integration

**Objective:** Tool DSL, registry, logical endpoints, tool authorization, REST and Oracle AI interoperability boundary.

**Prerequisites / dependencies:** Phase 4 governed execution/results; VAL-003.

**Deliverables:** Tool DSL, registry, logical endpoints, tool authorization, REST and Oracle AI interoperability boundary.

**Implementation tasks:** Implement source-to-tool publication, filtered discovery, invocation and selected SDK adapter; no Oracle-specific core.

**Acceptance criteria:** Generic external client invokes authorized tool; hidden/revoked tools stay unavailable; Oracle AI absent works.

**Technical risks:** Protocol negotiation, stale descriptor caches and privilege confusion.

## Phase 6 — Analytics Pipeline

**Objective:** DAG/node contracts, basic nodes, validation, runtime and visual studio.

**Prerequisites / dependencies:** Phase 4 typed datasets/runtime; Phase 5 for pipeline-to-tool publication.

**Deliverables:** DAG/node contracts, basic nodes, validation, runtime and visual studio.

**Implementation tasks:** Implement cycles/ports/types, safe scheduling, eleven P0 nodes, cancellation and publication.

**Acceptance criteria:** Visual DAG runs with exact revision; invalid cycles/types/actions and unauthorized intermediates denied.

**Technical risks:** Join fan-out, intermediate leakage and cascading cancellation.

## Phase 7 — Internal Analytics Assistant

**Objective:** Provider ports, analytical context, conversations, governed calls, chat and evidence responses.

**Prerequisites / dependencies:** Phase 5 governed tools and Phase 6 pipeline tools; exposure/provider security review.

**Deliverables:** Provider ports, analytical context, conversations, governed calls, chat and evidence responses.

**Implementation tasks:** Implement scoped retention/context, one validated provider adapter, prompt defenses and evidence UI.

**Acceptance criteria:** Assistant cannot exceed caller; calculations cite core results; provider-off analytics still works.

**Technical risks:** Prompt injection, provider egress and conversation isolation.

## Phase 8 — Analytical Experience

**Objective:** P0 exploration/tables/charts/saved analyses; separate P1 dashboard/BI/scheduling enhancements.

**Prerequisites / dependencies:** Phase 4 results; Phases 6/7 experience integration.

**Deliverables:** P0 exploration/tables/charts/saved analyses; separate P1 dashboard/BI/scheduling enhancements.

**Implementation tasks:** Complete basic result UX; split P1 backlog for dashboard, tested BI adapter and optional schedules.

**Acceptance criteria:** P0 table/chart/provenance journey complete without P1 enhancements.

**Technical risks:** Scope inflation and inconsistent output policies across views.

## Phase 9 — Enterprise Readiness

**Objective:** Security/integration/load tests, on-premise install, recovery runbooks and acceptance evidence.

**Prerequisites / dependencies:** All P0 paths integrated; licensing/compatibility/SLO/recovery issues resolved or gated.

**Deliverables:** Security/integration/load tests, on-premise install, recovery runbooks and acceptance evidence.

**Implementation tasks:** Rehearse install/upgrade/restore, verify offline targets, run denial/load tests and triage release blockers.

**Acceptance criteria:** All P0 acceptance assertions and operator-approved non-functional gates have actual evidence.

**Technical risks:** Untested operations, missing keys and unsupported compatibility claims.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

Phase 0.1 hardening adds no product features. Use the [Phase 1 implementation specification](phase-01-platform-foundation.md), [task backlog](phase-01-backlog.md) and [readiness gates](readiness-gates.md) before authorizing work. ADR-036 direction is Accepted; package import/export remains P1. Critical security issues block their corresponding effects, not all pure domain code.
