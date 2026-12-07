# Deployment Topology

Status: draft engineering specification; no production implementation exists.

## Logical design view

```mermaid
flowchart TB
  subgraph ENT[Dedicated enterprise processing environment]
    EDGE[TLS ingress and identity boundary]
    CP[Control-plane modular monolith and protocol hosts]
    PG[Dedicated PostgreSQL and protected audit]
    subgraph DP[Single P0 data plane]
      QR[Query process]
      AW[Analytics process]
      BW[Background process]
      ER[Isolated extension runtime]
      ART[Scoped analytical artifacts]
    end
    SEC[Approved secret provider]
    SRC[Read-only enterprise sources]
    EDGE --> CP --> PG
    CP -->|authenticated scoped jobs| QR
    CP --> AW
    CP --> BW
    AW --> ER
    QR --> SRC
    BW --> SRC
    QR --> ART
    AW --> ART
    QR --> SEC
  end
  EXT[Optional approved LLM BI Oracle AI consumers] -. governed ingress or egress .-> EDGE
  FUT[Future additional data plane] -. versioned secure registration .-> CP
```

## Boundary interpretation

This target topology includes future execution capabilities; the currently authorized phase is the management-only subset described below.

## Phase 1 subset

Phase 1 enables only authenticated management/UI and approved dedicated PostgreSQL, local/optional OIDC identity, policy, secret and audit adapters within the existing deployment boundary. Query, analytics, extension execution and scheduler boxes above are later capabilities, not Phase 1 running services. No service mesh, broker, distributed plane, LLM or Oracle AI dependency is introduced. Workload/requester separation applies when those execution hosts are later enabled.

Solid arrows identify labelled responsibilities/data or call flows; dotted arrows identify optional/future capabilities where shown. Management definitions are not analytical data execution, and a process boundary does not grant extra authority. This is target design with P0/P1 annotations, not deployed infrastructure.

Review against [architecture](../03-architecture/architecture-overview.md), [tenant isolation](../04-domain/tenant-isolation.md) and [MVP scope](../12-mvp/mvp-scope.md). Mermaid source is provided; rendering is a separate documentation review step.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
