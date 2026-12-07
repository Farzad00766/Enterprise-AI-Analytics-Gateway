# Architecture Overview

Status: draft engineering specification; no production implementation exists.

## Target and MVP

Use a Hybrid Modular Architecture: management is a modular monolith, while Query Runtime, Analytics Workers, Extension Runtime, Background Job Workers and Scheduler are separate processes or appropriately isolated runtimes. The scheduler is P1; its architectural separation does not make scheduling P0. One data plane is used initially.

## Dependency direction

Hosts/adapters → application ports → owned domain. Domain cannot depend on FastAPI, SQLAlchemy, Celery, MCP, LLM providers or analytical libraries. Product Semantic DSL → Logical Analytical Representation → Execution Plan → Engine Interface → native SQL/DuckDB/Polars/future adapters. Engine names are candidates, not mandatory dependencies.

## Responsibility and trust boundaries

Control plane owns management definitions and revisions. Data plane owns scoped analytical execution, intermediate storage and output enforcement. Policy decisions are enforced at both ingress and execution/delivery. See [container diagram](../14-diagrams/container-diagram.md), [context inventory](../04-domain/bounded-contexts.md) and [security architecture](../08-security/security-architecture.md).

## Release gate

Phase 0.1 accepts definition/revision/publication/execution separation under [ADR-036](../adr/ADR-036-definition-revision-publication-execution-separation.md) while retaining resource-specific lifecycle and storage mechanics as proposals. The [Platform Foundation specification](../13-development/phase-01-platform-foundation.md) defines the next implementation boundary; [readiness gates](../13-development/readiness-gates.md) distinguish pure domain code from protected effect enablement. No future analytical subsystem must be implemented merely to start isolated Phase 1 modeling.

No production business logic exists. Review contracts and architecture, resolve blocking PoCs, then implement the roadmap in dependency order.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
