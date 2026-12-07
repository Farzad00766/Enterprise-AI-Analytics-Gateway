# Implementation Dependencies

Status: draft engineering specification; no production implementation exists.

## Critical dependency graph

```mermaid
flowchart LR
  F[Phase 0 foundation review] --> I[Phase 1 identity policy isolation]
  I --> C[Phase 2 connectivity catalog]
  C --> S[Phase 3 semantic metrics]
  S --> Q[Phase 4 query execution results]
  Q --> T[Phase 5 REST MCP tools]
  Q --> P[Phase 6 typed pipelines]
  T --> P
  T --> A[Phase 7 assistant]
  P --> A
  Q --> U[Phase 8 result experience]
  A --> U
  U --> R[Phase 9 enterprise verification]
  Q -. separate P1 work .-> B[BI dashboards schedules import export]
```

Early identity/policy/secret/audit and SQL/communication PoCs block protected execution. Result UI work can proceed after query contracts, but P0 release requires pipeline/tool/assistant integration. No P1 block is on the P0 critical path. For each phase see [roadmap](development-roadmap.md) and blocking [validation issues](open-issues-and-validation.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

[Phase 1 task ordering](phase-01-backlog.md) distinguishes pure models from validated security adapters and protected effects. P1-011 durable audit intent precedes credential/authentication effect enablement; VAL-006/013/016/017 remain mandatory. ADR-036 separation is accepted; unresolved package mechanics do not block unrelated membership/value-object work.
