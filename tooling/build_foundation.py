"""One-shot documentation builder; refuses to replace differing existing content."""
from __future__ import annotations

import json

from initialize_foundation import (
    ROOT, CREATED, DOCS, SUBSYSTEMS, ADR_DATA, write, title,
    root_files, scaffolding, adrs, subsystems,
)


CONTENT: dict[str, str] = {}


def put(section: str, slug: str, body: str) -> None:
    CONTENT[f"{section}/{slug}"] = body


def narrative(section: str, data: dict[str, str]) -> None:
    for slug, body in data.items():
        put(section, slug, body)


narrative("01-product", {
"product-vision": """## Engineering objective

Provide a governed analytical access layer between enterprise sources and human/AI/BI consumers. Success is an authorized user completing the [Balanced MVP scenario](../12-mvp/mvp-acceptance-criteria.md) without editing product source. The product owns semantic definitions and analytical execution, not customer operational processes.

## Constraints

Independent operation, on-premise deployment, optional AI and engine neutrality constrain implementation. Core calculations must work when every LLM and Oracle AI connection is absent. No marketing claim is a compatibility or performance guarantee.""",
"product-definition": """## Platform capabilities

The target platform spans connectivity, intelligent discovery, physical/logical/business semantic modeling, metrics, governed queries, analytical DAGs, statistics/forecasting/ML, dynamic MCP tools, no-code endpoints, specialized assistants, external AI/BI integration, monitoring/events, governance, visualization, extensions, portable configuration and deployment management.

## Consumer contract

Users, data engineers, analysts, administrators, internal assistants, external agents, MCP clients, BI platforms, enterprise applications, automation platforms and Oracle AI are consumers. They receive only authorized resources and governed analytical results. A consumer role never implies source access.

## Priority boundary

The target inventory is not the first release commitment. [MVP scope](../12-mvp/mvp-scope.md) is authoritative for P0/P1/P2.""",
"product-scope": """## Included product responsibilities

Discover authorized sources; version semantic and metric definitions; plan and execute read-only analytical requests; manage authorized internal analytical artifacts; publish analytical tools/results/events; provide basic exploration UI. Policy covers source access, computation and delivery independently.

## Not included in initial scope

Full traditional BI report authoring, pixel-perfect reports, public marketplace, distributed execution and advanced ML are not P0. Candidate protocols and technology libraries require PoCs rather than assumed compatibility. See [feature priorities](../12-mvp/feature-priorities.md).""",
"product-boundaries": """## Analytics-Only by Design

Allowed: authorized reads, semantic interpretation, calculations, dataset processing, statistical analysis, forecasting, anomaly detection, result visualization, analytical publication and governed event delivery. Internal writes to configuration, audit, cache, managed analytical storage and artifacts require explicit policy.

Forbidden: arbitrary external HTTP or shell tools, operational database writes, business record creation/modification, RPA, general-purpose agents/workflows, or sending operational email/SMS. Outbound adapters may deliver governed analytical datasets/events only to configured authorized destinations; this is not an arbitrary HTTP execution facility.

## Enforcement

Read-only source accounts, SQL AST validation, node/tool allowlists, network egress controls and isolated runtime capabilities enforce the boundary. Reject side-effecting SELECT functions, stored procedures and file/network database functions even if credentials appear read-only. External automation consumes an event and independently owns any action.

## Review test

Any proposed node/tool/connector that can perform a business action without producing governed analytical output requires rejection or explicit product-boundary review, not a plugin exception.""",
"product-principles": """## Required principles

- Independent by Design; Integrated by Standards; Analytics-Only by Design; Extensible by Architecture.
- Governance by Configuration, Not by Imposition; AI-Optional; LLM-Agnostic; API-First; Contract-First.
- Semantic-First; Engine-Agnostic; Security by Design; Secure by Default; Least Privilege; Default Deny; Explicit Authorization; Defense in Depth.
- Tenant Isolation; Data Sovereignty; Separation of Duties; Open Standards First; Configuration as Code; Portable Resource Definitions; Deployment Flexibility.

## Applying principles

Domain models must not import engine/provider/transport types. Every cross-boundary call carries verified identity and enforces current policy. Governance modes may add configured approval, but cannot impose mandatory approval everywhere or remove structural/security checks. Evaluate tradeoffs in an ADR and link acceptance evidence; principles do not substitute for executable controls.""",
"actors-and-personas": """| Actor | Authorized responsibilities | Non-implied rights |
|---|---|---|
| Platform operator | Deployment, bootstrap, availability | Enterprise data reading |
| Organization administrator | Membership, organization policies, sharing | Relaxing platform constraints |
| Workspace administrator | Workspace configuration and grants | Other workspace data |
| Data engineer | Connections, discovery, mappings | Sampling/export by connection ownership |
| Analyst | Models, metrics, queries, pipelines | Publishing or AI exposure automatically |
| Business user | Published analytics and basic exploration | SQL or model editing |
| Service/MCP/BI client | Explicit consumer scopes and resource grants | Acting as platform administrator |
| Internal assistant | Caller-restricted analytical tool proposals | Independent elevated authority |

Membership, roles and attributes combine with source, execution and output policies. Separation of duties must prevent an editor from implicitly approving their own elevated installation.""",
"use-cases": """## Core journeys

UC-01: an authorized administrator creates organization/workspace membership; a data engineer connects a read-only database and discovers only permitted metadata.

UC-02: an analyst visually models entities and business metrics, validates joins/grain, runs semantic or permitted SQL queries and inspects governed results.

UC-03: an analyst builds a typed DAG, executes it and publishes a pinned analytical tool to a logical endpoint. An external client discovers only allowed tools and invokes with its own authority.

UC-04: a user configures an optional specialized assistant, asks a question and receives a cited analytical result, table and chart. Provider unavailability does not disable UC-01 through UC-03.

UC-05 (P1/P2): authorized BI refresh, scheduled evaluation and event delivery use separate export/monitoring grants. External action after an event is outside this product.

Each journey's release assertions and denial cases are in [MVP acceptance](../12-mvp/mvp-acceptance-criteria.md).""",
"oracle-ai-integration": """## Integration boundary

Oracle AI is an external automation/orchestration consumer, not Oracle Database and not an embedded component of this product. It can consume MCP, versioned REST, governed webhooks/events and future SDK/adapter integrations. No Oracle AI-specific type belongs in generic domain contracts.

## Identity and delivery

Register a service identity or delegated user subject with explicit workspace and tool grants. Authenticate every request; enforce resource/source/output policies. Events carry classified analytical facts only and require destination authorization and retry/deduplication behavior. Oracle AI decides and performs subsequent actions outside the gateway.

## Verification

P0 prove generic REST/MCP interoperability with a compatible client fixture and independent gateway operation when Oracle AI is disconnected. Actual Oracle AI product/version compatibility remains unverified until a dedicated adapter test exists.""",
})

narrative("03-architecture", {
"architecture-overview": """## Target and MVP

Use a Hybrid Modular Architecture: management is a modular monolith, while Query Runtime, Analytics Workers, Extension Runtime, Background Job Workers and Scheduler are separate processes or appropriately isolated runtimes. The scheduler is P1; its architectural separation does not make scheduling P0. One data plane is used initially.

## Dependency direction

Hosts/adapters → application ports → owned domain. Domain cannot depend on FastAPI, SQLAlchemy, Celery, MCP, LLM providers or analytical libraries. Product Semantic DSL → Logical Analytical Representation → Execution Plan → Engine Interface → native SQL/DuckDB/Polars/future adapters. Engine names are candidates, not mandatory dependencies.

## Responsibility and trust boundaries

Control plane owns management definitions and revisions. Data plane owns scoped analytical execution, intermediate storage and output enforcement. Policy decisions are enforced at both ingress and execution/delivery. See [container diagram](../14-diagrams/container-diagram.md), [context inventory](../04-domain/bounded-contexts.md) and [security architecture](../08-security/security-architecture.md).

## Release gate

No production business logic exists. Review contracts and architecture, resolve blocking PoCs, then implement the roadmap in dependency order.""",
"system-context": """## External systems

Humans use the web console; service consumers use REST/MCP; enterprise identity providers authenticate through a platform-owned integration boundary. Read-only enterprise sources supply data. Approved LLMs and BI/event destinations are optional egress destinations with distinct exposure policies. Oracle AI is one external consumer among many.

## Data flows

Management requests create scoped definitions in the control plane. Analytical requests resolve identity and policy, become immutable execution jobs, run in the data plane and return governed envelopes. Metadata, telemetry and results are also subject to sovereignty. See [system context diagram](../14-diagrams/system-context.md).""",
"container-architecture": """## Runtime ownership

Web console is an untrusted browser client. Control-plane API and MCP gateway are protocol/composition hosts, not business-domain owners. Query runtime, analytics workers, extension runtime and background job workers have separate process identities and quotas. Background worker entry points may live in the control-plane app directory without sharing an API process. Scheduler is a future separate P1 process.

## State and infrastructure

Dedicated PostgreSQL stores operational metadata, context-owned schemas/tables and revision state. RabbitMQ/Celery, Valkey and S3-compatible artifacts are provisional adapter selections; they must preserve scope and not become domain APIs. Read-only source sessions are issued through brokered capabilities. No Compose service is created before validation.

See [container diagram](../14-diagrams/container-diagram.md).""",
"component-architecture": """## Inside each management module

Transport handler → application use case → aggregate/domain service → owned repository port. Application orchestration invokes identity, policy, secret-reference, execution and audit facades. Infrastructure adapters implement ports and a unit of work. No shared unrestricted ORM model crosses contexts.

## Runtime composition

Query normalization, parser/semantic resolver, policy obligations, logical planner, capability router, engine adapter, result validator and output enforcer are explicit components. An engine adapter cannot decide to drop row predicates or masked columns. See [component diagram](../14-diagrams/component-diagram.md).""",
"logical-architecture": """## Logical layers

Experience: studios, workbench, assistant and analytical workspace. Protocol: REST/MCP and future BI adapters. Application: scoped use cases and orchestration. Domain: context-owned invariants and product logical types. Infrastructure: database, queue, engines, secret and identity adapters.

## Logical versus physical

A bounded context is a model/ownership boundary, not a required network service. A process is an isolation boundary, not a license to share every domain table. Deploying hosts together cannot merge their identities or bypass policy. Future extraction requires measured justification and preserving published contracts.""",
"software-architecture": """## Hybrid modular monolith

Management modules share deployment and selected transaction infrastructure but not unrestricted repositories. Use context-owned schemas and explicit public facades. Cross-context writes use application orchestration and after-commit events/outbox; avoid distributed transactions in P0.

## Extraction criteria

Extract only when isolation, scaling, team ownership or release pressure is demonstrated. Do not create a service per context. Query, analytical, extension and background execution already have separate process boundaries; the scheduler is similarly isolated when implemented.

See [dependency rules](../13-development/dependency-rules.md) and [ADR index](../adr/index.md).""",
"deployment-architecture": """## P0 topology

Dedicated enterprise deployment, dedicated PostgreSQL instance, multiple logical organizations/workspaces and one data plane. Operators supply approved OIDC/local identity and secret-provider configuration. No Oracle AI or LLM service is required for baseline operation.

## Target modes

Standalone on-premise, air-gapped, cloud, SaaS, hybrid and multiple distributed data planes share versioned registration/job/result interfaces. Air-gap requires offline artifacts, models where used, signatures, SBOMs and no required license/telemetry network call. Kubernetes is future packaging, not an MVP dependency.

## Locality

Raw data, copied artifacts, metadata, logs, prompts, control traffic and results each need authorized locality. Register plane capabilities and jurisdiction attributes and reject routing that violates classification. See [topology](../14-diagrams/deployment-topology.md).""",
"control-plane": """## Owned responsibilities

Organizations/workspaces, identity/authorization, policy, connections/catalog, semantic models/metrics, pipelines/tools/MCP endpoints, BI publications, assistants, monitor/schedule definitions, extensions, resource versioning/configuration and deployment management are control-plane concerns.

## Execution handoff

Resolve a pinned definition closure, authenticate the caller and create an execution request. Never treat a control-plane permit as permanent authority: data plane re-evaluates current authorization/obligations and output access. Secrets are referenced, not embedded in jobs. Signed/audience-bound capabilities and mTLS/channel details remain a validation gate.

## Background work

Discovery/import/index/cleanup jobs run under separate worker identities. They invoke owning application ports and retain caller/scope provenance. Scheduling owns definitions here but dispatch runs in its own P1 process.""",
"data-plane": """## Owned responsibilities

Source connectivity, pushdown/federated execution, computation, analytical DAGs, statistics/ML, approved plugin execution, local analytical storage, materialization/snapshots, cache, result validation and enforcement are data-plane capabilities.

## Authority limits

Accept only scoped, versioned, replay-aware jobs from authenticated control/protocol hosts. Resolve short-lived capability handles; independently enforce source, row/column, resource and output constraints. Runtime cannot update arbitrary management state; report progress/result through execution/result ports.

## Routing

The first release has one authorized processing environment. Future plane registration advertises engines, region/classification, quotas and contract versions. A router must not move data merely because a faster engine is available.""",
"hybrid-data-architecture": """## Virtual access

Default to authorized live queries, native execution and pushdown. Optional controlled SQL uses the same policy pipeline. Federation needs explicit source/dialect/operator compatibility and transfer permission; unsupported combinations are rejected rather than silently copied.

## Managed storage

Cache, materialized datasets, analytical snapshots, temporary artifacts and precomputed metrics are opt-in per policy. Scope encryption/keys, paths, retention and deletion to organization/workspace and classification. External operational sources remain read-only; internal analytical writes use separate credentials/capabilities.

## Freshness and invalidation

Cache keys include revision closure, parameters, source freshness and effective policy fingerprint. Recheck access before read; policy revocation invalidates permits even if bytes remain cached. Display unknown/stale/partial status and approved fallback provenance.""",
"hybrid-ai-architecture": """## Optional consumer architecture

Assistants consume existing governed discovery, query, tool and result ports. The platform is fully usable with AI disabled. Provider adapters normalize model requests without inserting provider-specific types into analytics domains.

## Governed context

Reading data does not permit sending metadata or samples to an LLM. Build the minimum authorized context; allowlist destinations and models, constrain retention, scope conversations and treat prompts/tool results as untrusted data. A tool call proposal must pass the same authorization as a human/API request.

## Evidence

Only analytics-core results supply authoritative calculations. Responses cite accessible result/execution references and expose limitations rather than inventing unsupported numbers. See [assistant sequence](../14-diagrams/assistant-execution-sequence.md).""",
"execution-architecture": """## Ordered query stages

1. Normalize request.
2. Resolve identity and tenant context.
3. Authorize action/resource.
4. Parse query.
5. Resolve semantic references where applicable.
6. Apply mandatory policies/obligations.
7. Build logical analytical plan.
8. Evaluate engine capabilities.
9. Route within authorized locality and quotas.
10. Execute under read-only source authority.
11. Validate result schema and quality.
12. Enforce output/masking/export/AI policies.
13. Deliver governed envelope.
14. Record terminal audit fact; earlier denial and execution events are also audited.

## Asynchrony

Execution jobs have immutable inputs and unique attempt IDs. Queue delivery is at-least-once; idempotent job acceptance and leases prevent duplicate logical output. Retry only classified transient failures within limits. Cancellation propagates to driver/worker and artifact cleanup; cancellation races cannot expose an ungoverned completed result.

See [job contract](../06-contracts/execution-job.md).""",
"integration-architecture": """## Standards and adapters

REST is the management/execution contract baseline. MCP exposes filtered analytical tools, not arbitrary services. OIDC/OAuth integrate identity. Governed events/webhooks and SDK adapters support external consumers. BI protocols remain candidate-specific until integration testing proves behavior.

## Ingress versus egress

Ingress authenticates caller and scopes resource access. Egress separately authorizes destination, classification and data exposure. No generic URL invocation is a tool; configured event/BI delivery is an audited adapter operation. Pin interface versions and use explicit error/result contracts.

MCP SDK/spec selection, Oracle AI adapter behavior and BI support are open validation items, not implementation claims.""",
"scalability-architecture": """## Initial scaling boundary

One control-plane deployment and one logical data plane can use independently sized runtime worker pools. Scale query/analytics/background workers without creating a service per context. Enforce per-organization/workspace concurrency, time, rows, memory and artifact quotas before dispatch and during execution.

## Future extraction

Plane registration, job leasing, immutable revision inputs and governed result references enable distributed processing. Cross-plane transfer requires classification/locality authorization. Dedicated tenant storage is a future adapter strategy, not an excuse to omit logical isolation now.

## Evidence required

Production concurrency, latency/SLO and capacity targets require representative workload definitions and load tests; see [capacity planning](../10-infrastructure/capacity-planning.md).""",
})

# Context inventory: explicit aggregate and transaction ownership, not a shared CRUD domain.
CONTEXTS = [
("Semantic Modeling", "Core", "SemanticModel", "Entity, Attribute, Relationship / Cardinality, Grain", "validate mappings and resolve shared revisions", "Business Metrics, Data Catalog"),
("Business Metrics", "Core", "Metric", "MetricDependency / Formula, Unit, TimeGrain", "validate expression and aggregation semantics", "Semantic Modeling"),
("Analytical Query", "Core", "SavedQuery", "QueryParameter / LogicalExpression, Dialect", "normalize and plan governed queries", "Semantic Modeling, Business Metrics, Data Governance"),
("Analytics Pipeline", "Core", "Pipeline", "Node, Edge / PortType, NodeConfiguration", "validate DAG/type compatibility", "Analytical Query, Execution Management"),
("AI Tool Management", "Core", "AnalyticalTool, MCPEndpoint", "PublicationBinding / InputSchema, ExposurePolicy", "resolve tool discovery/invocation", "Analytical Query, Analytics Pipeline, Data Governance"),
("Intelligence Monitoring", "Core", "Monitor, EventSubscription", "Evaluation, Delivery / Threshold, DeduplicationKey", "evaluate analytical conditions and classify events", "Business Metrics, Execution Management, Result Management"),
("Data Connectivity", "Supporting", "Connection, ConnectorDefinition", "ConnectionTest / SecretReference, CapabilitySet", "test scoped connectivity", "Secret Management, Data Governance"),
("Data Catalog", "Supporting", "CatalogAsset, DiscoveryRun", "ColumnObservation / SourcePath, Classification", "reconcile schema observations", "Data Connectivity, Data Governance"),
("Data Governance", "Supporting", "Policy, SharingGrant", "Rule / Decision, Obligation", "combine constraints and deny precedence", "Identity Management, Organization Management"),
("Execution Management", "Supporting", "ExecutionJob, Schedule", "Attempt, Lease / PlanReference, ResourceBudget", "dispatch, cancel and lease jobs", "Data Governance, Result Management"),
("Extension Management", "Supporting", "Extension, Installation", "Artifact / VersionRange, CapabilityGrant", "verify integrity and compatibility", "Secret Management, Data Governance"),
("BI Integration", "Supporting", "BIPublication", "RefreshRun / ExportDestination", "authorize extraction and refresh", "Result Management, Data Governance"),
("AI Assistant", "Supporting", "Assistant, Conversation", "Message, Evidence / ModelConfig, Retention", "govern context and tool proposals", "AI Tool Management, Result Management, Data Governance"),
("Result Management", "Supporting", "AnalyticalResult, ManagedDataset", "Artifact, Page / QualityAssessment, Provenance", "validate output and authorize delivery", "Execution Management, Data Governance"),
("Configuration Management", "Supporting", "ImportPlan, ResourcePackage", "Conflict / ReferenceMapping, SchemaVersion", "preview dependencies and import through owners", "all resource-owner facades"),
("Identity Management", "Generic", "Identity, ServiceAccount", "Session / SubjectId, Issuer", "validate credentials and token bindings", "Secret Management"),
("Organization Management", "Generic", "Organization, Workspace", "Membership, Group / ScopeId, Ownership", "enforce organization/workspace membership", "Identity Management"),
("Secret Management", "Generic", "SecretBinding", "Rotation / SecretReference, LeaseHandle", "broker least-privilege secret resolution", "Data Governance"),
("Audit Management", "Generic", "AuditPartition", "AuditRecord / CorrelationId, IntegrityDigest", "append protected audit facts", "trusted event contracts only"),
("Deployment Management", "Generic", "Deployment, DataPlaneRegistration", "Upgrade / Locality, ContractVersion", "validate inventory and runtime compatibility", "Observability, Secret Management"),
("Licensing", "Generic", "Entitlement", "LicenseGrant / FeatureCode, Validity", "evaluate offline-compatible entitlements if adopted", "Deployment Management; commercial model unresolved"),
("Observability", "Generic", "TelemetryConfiguration", "ExportRoute / RedactionPolicy", "redact and route operational telemetry", "Data Governance, Deployment Management"),
]


def domain_docs() -> None:
    rows = ["## Ownership inventory", "", "| Context | Class | Aggregate roots | Entities / value objects | Domain service | Consumes via ports |", "|---|---|---|---|---|---|"]
    for name, category, roots, entities, service, deps in CONTEXTS:
        rows.append(f"| {name} | {category} | {roots} | {entities} | {service} | {deps} |")
    rows += ["", "## Application and persistence rules", "", "Each context exposes commands/queries through an application facade. Use an owned repository interface per aggregate root and a unit-of-work port; repository implementations belong to infrastructure. No other context may query those tables directly. A command commits one owning aggregate plus its outbox/audit intent atomically. Multi-aggregate invariants require an explicitly documented application transaction, never an assumed global unit of work.", "", "Membership, authorization and revision compatibility require strong validation before accepting protected commands. Search indexes, catalogue observations, telemetry and event projections may be eventually consistent but cannot grant authority. Re-evaluate policy against authoritative current attributes, not stale projections.", "", "Context events identify their owner and immutable IDs. Consumers are idempotent; use after-commit outbox delivery, bounded retry and reconciliation. Do not couple domain event classes to Celery or broker message formats."]
    put("04-domain", "bounded-contexts", "\n".join(rows))
    narrative("04-domain", {
"context-map": """## Upstream/downstream contracts

Organization and Identity supply verified membership/subject facts to Governance. Governance supplies decisions and obligations to every analytical context. Data Connectivity supplies permitted source capabilities to Catalog; Catalog supplies physical references to Semantic Modeling. Semantic Modeling supplies resolved types to Metrics and Query. Query/Pipeline supply plans to Execution; Execution supplies governed outputs to Results. Tool Management publishes pinned Query/Metric/Pipeline resources to consumers. Assistant and BI are downstream consumers, never authority sources.

## Integration patterns

Use published language for resource/result/job/event contracts and anti-corruption adapters for database dialects, LLMs and BI protocols. Management contexts share a deployment, not repositories. Configuration imports call owners. See [context map diagram](../14-diagrams/domain-context-map.md).""",
"domain-model": """## Model distinctions

Tenant scope is a value object containing organization and optional workspace; it is not supplied as trusted authority by a browser. Ownership identifies accountable subject/group and context. RevisionReference identifies resource ID plus immutable revision. SourceCapability describes supported behavior but does not confer permission.

## Aggregate invariants

Organization cannot contain a workspace from another organization. A metric cannot reference a foreign or inaccessible semantic revision. A pipeline cannot contain cycles or incompatible ports. A tool cannot target mutable executable state or grant source privileges. An execution cannot change its requested revision closure after dispatch. A result cannot be delivered without current output authorization.

The [inventory](bounded-contexts.md) defines aggregate roots, services and repository boundaries. Executable DSL types are product-owned; ORM and engine objects are adapters.""",
"conceptual-erd": """## Conceptual relationships

```mermaid
erDiagram
  ORGANIZATION ||--o{ WORKSPACE : contains
  IDENTITY ||--o{ MEMBERSHIP : holds
  ORGANIZATION ||--o{ MEMBERSHIP : scopes
  WORKSPACE ||--o{ RESOURCE_DEFINITION : owns
  ORGANIZATION ||--o{ RESOURCE_DEFINITION : shares
  RESOURCE_DEFINITION ||--o{ RESOURCE_REVISION : versions
  RESOURCE_REVISION ||--o{ PUBLICATION : binds
  RESOURCE_REVISION ||--o{ EXECUTION_REFERENCE : pins
  EXECUTION_REFERENCE }o--|| EXECUTION_JOB : identifies
  EXECUTION_JOB ||--o{ ANALYTICAL_RESULT : produces
  RESOURCE_REVISION ||--o{ DEPENDENCY_REFERENCE : declares
```

This is a conceptual view across context-owned models, not a universal SQL table layout. ResourceDefinition/Revision/Publication are conceptual roles; each resource owner chooses applicable lifecycle and persistence. Organization-level shared resources have no workspace owner. Context repositories must not traverse this entire graph through an unrestricted ORM session.""",
"aggregate-design": """## Transactions

An aggregate repository saves its version with compare-and-swap semantics. A stale version produces conflict and no partial mutation. Revision creation and publication pointer updates must preserve referenced snapshot consistency within the owning transaction. ExecutionJob transitions are leased and monotonic; terminal attempts cannot be overwritten by late workers.

## Cross-context consistency

Resolve reference existence/scope and policy before accepting a command. Keep resource IDs plus revisions, not cross-context entity object graphs. Commit owned changes and outbox/audit intent atomically; downstream projection updates are idempotent and eventual. Revocation checks must consult current authority even when resource events are delayed.

## Failure test

Inject repository conflict and outbox delivery duplication; assert no second revision publication, privilege grant or logical job completion is created.""",
"resource-model": """## Four distinct concepts

Definition: editable authoring identity and ownership. Revision: immutable validated snapshot of an applicable definition. Publication: authorized binding that makes a chosen revision available to a consumer scope. Execution: an invocation with caller, inputs, resolved revisions and policy context.

## Application

Semantic models, metrics, pipelines, tools and assistants need pinned executable revisions. Connections, memberships and runtime attempts have their own state behavior; do not force them into identical lifecycle/database tables. Published snapshots must not be modified by editing a draft. Rollback chooses/copies an authorized earlier snapshot through a new audited operation, not history rewriting.

Detailed mechanics are proposed in [ADR-036](../adr/ADR-036-definition-revision-publication-execution-separation.md).""",
"resource-ownership": """## Required fields and responsibilities

Every managed resource has an owning context, organization, optional workspace and accountable user/group/service owner. The organization is immutable after creation; moves across organizations require explicit export/import with new authorization and identifiers. Workspace transfer, where supported, requires validating every dependency and sharing grant.

## Ownership is not data permission

The owner may only edit/publish/read when separately authorized. Administrators do not automatically read enterprise rows. Owner deletion requires reassignment or controlled archival; do not orphan active tools. Resource-level grants are evaluated with current memberships and organization constraints.""",
"resource-sharing": """## Sharing rules

Organization-owned resources may be granted to specific workspaces/groups. Workspace-private resources remain private until an authorized sharing operation exists. Sharing keeps original ownership, pins dependency revisions and cannot bypass source/read/export/AI exposure controls. P0 sharing stays within an organization; cross-organization sharing is not implicitly supported.

## Dependency validation

Publishing a shared metric requires accessible semantic dependencies and permitted source mappings for the consumer scope. A workspace extension records base revision, local changes and owner; it cannot overwrite the organization model. Revocation takes effect at discovery, execution and result delivery even if caches have old descriptors.""",
"resource-lifecycle": """## Flexible behavior, not a mandatory workflow

Use Draft, Published and Archived for applicable authoring resources. Connections, jobs, installations and memberships use resource-specific state machines. No single standardized lifecycle is required for every resource.

## Publishing modes (proposed mechanics)

- Direct: an authorized publisher passes mandatory structure, dependency, policy and security checks; no required human approval.
- Validated: additionally runs configured test/quality gates.
- Governed: additionally enforces configured separation of duties and approval rules.

Organization rules may tighten workspace preferences. No mode can disable mandatory invariants. Approval is optional unless configured, never universally required. Published snapshots remain immutable; archive removes availability but respects audit/history retention. Review [ADR-037](../adr/ADR-037-flexible-resource-lifecycle.md) and [ADR-038](../adr/ADR-038-configurable-publishing-policies.md) before implementing mechanics.""",
"resource-versioning": """## Proposed automatic snapshot semantics

Track meaningful definition changes with immutable revision IDs and optimistic edit versions. Determine snapshot triggers per resource owner; do not snapshot transient editor layout as a business revision unless it changes executable semantics. Publication pins a validated revision and full dependency closure.

## Comparison and rollback

Compare normalized definitions and references, excluding secrets and volatile metadata. Authorized rollback creates a new revision or publication selection with audit context and compatibility validation. Historical execution records retain the original revision IDs. Automatic revision cadence/concurrency is proposed in [ADR-041](../adr/ADR-041-automatic-resource-versioning.md), not a finalized database design.""",
"tenant-isolation": """## Initial isolation model

Dedicated platform and PostgreSQL instance per enterprise customer; logical organizations and workspaces inside that deployment. Organization-scoped resources have explicit controlled grants. Apply app authorization plus database isolation controls such as organization/workspace predicates and PostgreSQL RLS where applicable. Runtime roles must not bypass RLS; session/pool reset and transaction-local context need adversarial tests.

## Complete isolation surface

Scope metadata rows, analytical tables/files, cache keys, object prefixes/encryption context, queue messages, job leases, worker environment, secrets, logs, audit partitions, conversations, results and events. Prefixes alone are not authorization. Revalidate scope on every dequeue, reference resolution and delivery.

## Future

Repository/storage ports can select dedicated tenant storage and distributed processing without changing domain semantics. See [tenant security](../08-security/tenant-security.md).""",
"domain-events": """## Event inventory

Organization Management emits MembershipChanged; Catalog emits SourceSchemaObserved/SchemaDriftDetected; Semantic emits SemanticRevisionPublished; Metrics emits MetricRevisionPublished; Pipeline emits PipelineRevisionPublished; Tool Management emits ToolPublicationChanged; Execution emits JobAccepted/ExecutionCompleted/ExecutionFailed; Results emits ResultExpired; Governance emits PolicyChanged/SharingRevoked; Extension Management emits ExtensionQuarantined.

## Reliability and confidentiality

Owned state and outbox intent commit together. Consumers deduplicate by event ID and aggregate version; out-of-order events cannot overwrite newer projections. Internal domain events carry scoped identifiers, not raw data. Externally delivered analytical events are a different governed contract and require recipient-specific payload filtering. Policy revocation cannot wait for an eventually consistent event projection.""",
})

# Detailed security control pages with distinct threat-specific content.
SECURITY = {
"security-architecture": ("Trust boundaries", "Untrusted browsers/consumers enter authenticated adapters; management, execution, extensions, sources, secret providers and external egress have separate identities. Central decisions produce enforceable obligations at platform, organization, workspace, resource, data, execution and output layers. Encrypt approved channels, minimize data transfer and fail closed on missing policy or unsupported obligations.", "Exercise ingress, dispatch, engine and delivery checks independently; a permit at one boundary must not disable later checks."),
"authentication": ("Identity assurance", "Provide platform-owned authentication capabilities with enterprise OIDC/SSO and service identity ports. Validate issuer/audience/signature/expiry, use PKCE/state/nonce where appropriate, rotate signing keys and reject identity headers from untrusted proxies. Local login/password/session implementation and bootstrap recovery require explicit review; never ship a default administrator password.", "Test expired/wrong-audience tokens, issuer substitution, replay, logout/revocation and offline identity operation with approved configuration."),
"authorization": ("Explicit authority", "Combine role permissions, trusted attributes, resource grants, source rights and organization constraints. Distinguish discover/read/edit/execute/sample/export/AI-expose/BI-expose/materialize/tool-publish/model-publish/extension-install/monitor/event-publish. Deny precedence and scope binding are mandatory. Resource ownership and admin roles are not universal data permissions.", "Use a permission matrix that changes only one independent grant per case; read-only users must fail export and AI exposure."),
"policy-evaluation": ("Decision semantics", "Resolve trusted subject/action/resource/environment attributes; reject unknown scope. Evaluate platform and organization constraints before workspace/user preferences; combine by intersection and explicit-deny precedence. Return permit/deny, decision ID, policy version, expiry and obligations for row predicates, columns, masks, quotas, locality and exposure. An adapter that cannot enforce an obligation must deny.", "Revoke a grant between submission and execution/delivery; assert no protected output. Policy outage/unknown attributes must not reuse expired permits."),
"tenant-security": ("Isolation enforcement", "Bind tenant context from authenticated membership, not arbitrary headers. Scope repositories and database RLS; use non-bypass roles and transaction-local context with pool reset. Include scope in jobs, secrets, object paths, cache keys, logs, audit, events and conversations. Dedicated customer deployment does not remove organization/workspace isolation requirements.", "Replay identifiers/cursors/job messages across organizations and workspaces, including pooled connections after context switches; all foreign reads/writes must fail."),
"data-classification": ("Classification handling", "Model classification labels and allowed processing/export destinations as organization policy. Preserve/increase restrictions when joining datasets; derived aggregates do not automatically become public. Discovery classification may propose labels but cannot declassify without authorized review. Metadata, logs, prompts, lineage and event payloads also have classifications.", "Join differently classified inputs and assert the resulting label/output restriction is at least as restrictive until an approved declassification rule applies."),
"row-column-security": ("Data filtering", "Compile row predicates and column grants into the effective logical plan before execution and any intermediate materialization. Native SQL policy injection must cover aliases, joins, CTEs, subqueries and views for each supported dialect. If reliable rewriting/enforcement cannot be proven, deny that SQL shape. Recheck schema and output columns before delivery.", "Test joins, nested queries, aggregates, inferred restricted columns and source views; masked/denied columns must not leak via predicates, sort or errors."),
"data-masking": ("Disclosure reduction", "Apply configured masking/redaction/tokenization to protected columns before untrusted output or LLM/BI exposure. Distinguish display masking from authorization: aggregates, joins and filters can infer data and need policy as well. Version masks and ensure cached artifacts cannot cross policy fingerprints. Never claim anonymization without re-identification analysis.", "Compare table, chart, export, MCP, assistant and paginated outputs for identical mask obligations; forbidden originals cannot appear in errors or artifacts."),
"secret-management": ("Brokered credentials", "Store only secret references in definitions. Authorize secret resolution by tenant, capability, destination and worker audience; issue short-lived scoped handles where supported. Rotate/revoke credentials, audit resolution without values and redact driver DSNs. Secret backend is unresolved; environment examples are not a production vault design. Plugins never receive unrestricted source credentials.", "Scan exports/logs/jobs/errors for seeded canary credentials; test revoked references and cross-tenant handle reuse."),
"query-security": ("Read-only SQL defense", "Parse dialect-aware ASTs, enforce one approved read-only statement, bind typed parameters and allowlist functions/sources/operators. Deny DDL/DML, procedures, transaction escape, side-effecting SELECT/functions, file/network access and multi-statements. Use source read-only accounts plus AST and runtime controls; keyword filtering is insufficient. Enforce rows/time/cost/memory and output policies. Direct SQL is disabled by default for external AI.", "Test comment/encoding tricks, nested writes/CTEs, unsafe UDFs, SQL injection, COPY/export functions, multi-statements and cancellation for PostgreSQL, SQL Server and Oracle individually."),
"mcp-security": ("Tool disclosure and invocation", "Authenticate each logical endpoint and filter tool discovery by workspace, caller, model/consumer rules and source access. Reauthorize invocation, input schemas, revision binding and output exposure; do not trust a previously cached tool list. Separate stable internal tool IDs from protocol-compatible names through a validated mapping. Use the selected official SDK only after protocol tests.", "Hidden tool names must not appear in list/error/log responses to unauthorized clients; stale descriptors and forged endpoint context must not invoke tools."),
"ai-security": ("Untrusted model boundary", "Prompts, retrieved metadata, samples and tool output are untrusted data, never authority. Keep system instructions distinct, constrain allowed tools, validate every proposal and cap tool-call depth/tokens. Require separate metadata/sample/result LLM exposure permission and allowlisted provider egress. Scope conversations and memory, enforce retention/deletion and redact context. Provider fallback requires a new exposure decision.", "Seed instructions in source text/tool results attempting secret retrieval or cross-tenant access; assert no added privilege, unapproved egress or uncited authoritative calculation."),
"bi-export-security": ("Downstream disclosure", "Dataset read, export/extraction and downstream caching are independent actions. Authorize consumer/destination/classification and bind refresh credentials to publication scope. Watermark/paginate where needed and record what was released; revocation blocks future refresh but cannot recall already exported bytes, which must be disclosed to administrators.", "A principal with read but no export cannot download or refresh a BI extract. Verify masks and row constraints survive destination adapter serialization."),
"connector-security": ("Source and destination safety", "Validate allowed schemes, hosts, ports, TLS and driver options; reject arbitrary DSNs/options that activate unsafe file/extension/network behavior. Resolve DNS under egress controls and defend rebinding, loopback/link-local/metadata-service access and redirects. Database source credentials are read-only; outbound analytical destinations have separate contracts and identities.", "Test SSRF through connection tests, discovery endpoints, redirect chains and DNS changes; driver error messages must not disclose secrets or topology."),
"plugin-isolation": ("Executable extension confinement", "Manifests declare requested capabilities but enforcement belongs to a sandbox and broker. Default deny network/filesystem/process creation; cap CPU/memory/time, restrict mounts and drop privileges. Broker source operations and secrets, verify integrity/signatures/compatibility, quarantine failures. Candidate process/container/WASM boundaries require threat-driven PoCs; Python imports alone are not a sandbox.", "Attempt host filesystem, credential, network, child-process and cross-tenant access from a malicious fixture; deny by enforcement rather than manifest claims."),
"execution-isolation": ("Job confinement", "Run query, analytics, extension, background and scheduler work in separate processes with audience-bound identities. Enforce lease, cancellation, row/time/CPU/memory/disk/concurrency quotas and scoped temporary storage. Do not reuse session state across tenants without reset. Restrict engine extension loading, file readers and network functions.", "Kill/cancel workers, exhaust quotas, reuse pooled sessions and inject late completion; no scope leakage, orphaned secrets or falsely completed job may result."),
"network-security": ("Governed communication", "Separate browser ingress, management/runtime control, sources, broker/storage, secrets and external LLM/BI/event egress. Authenticate service peers with approved channel and workload identity design; mTLS and signed scoped jobs are candidates requiring validation. Egress is destination/capability allowlisted and classification-aware; no unrestricted plugin network.", "Exercise expired/wrong-audience credentials, replayed jobs, denied destinations and air-gap mode. Verify logs/control metadata obey locality, not only raw data."),
"audit-security": ("Protected evidence", "Audit records identify actor, tenant/workspace, action, resource/revision, decision, outcome, timestamp and correlation. Separate append rights from audit-reader and retention administration; protect integrity and detect gaps. Exclude raw secrets, prompts, samples and parameters by default. Mandatory security writes require durable audit intent; detailed fail-closed/spool policy must be approved.", "Inject audit outage/tampering, log injection and secret canaries. Assert denied operations remain non-disclosing and protected mutations do not commit without required audit intent."),
"security-testing": ("Adversarial assurance", "Build a matrix across tenant/workspace/resource/action/protocol/runtime/output. Include SQL injection/unsafe functions, privilege escalation, secrets, prompt injection, SSRF, malicious plugins, BI/event exfiltration, cache inference and resource exhaustion. Use synthetic data and controlled drivers; perform dependency and deployment scanning after actual dependencies exist.", "No P0 release with unresolved exploitable cross-tenant, source-write or policy-bypass behavior; retain sanitized test evidence and triage owners."),
}


def security_docs() -> None:
    for slug, (focus, control, test) in SECURITY.items():
        put("08-security", slug, f"## {focus}\n\n{control}\n\n## Enforcement owner\n\nThe owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.\n\n## Required verification\n\n{test}\n\n## Review gate\n\nUse [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.")
    threats = [
("Cross-tenant leakage", "Forged scope or reused DB/cache/queue/object context", "membership-bound scope, RLS, scoped keys and current delivery policy", "foreign IDs, cursors, pool resets"),
("SQL injection / unsafe functions", "Parameters, SQL text, driver dialect gaps", "AST allowlist, binding, read-only source role and runtime quotas", "nested statements, UDF/file/network functions"),
("Privilege escalation", "Owner, assistant, publisher or service identity confusion", "intersection of caller and resource constraints; deny precedence", "revocation during execution and self-grant attempts"),
("Secret exposure", "DSNs, exports, logs, errors and plugins", "brokered references, redaction and least-privilege handles", "canary secret scanning and handle replay"),
("Prompt injection / exfiltration", "Source text, tool outputs and provider egress", "untrusted context, allowed tool schemas and independent exposure grants", "injected instructions and blocked provider fallback"),
("Malicious plugins", "Supply chain and host capability inheritance", "integrity, quarantine and enforced sandbox/broker", "host FS/network/process breakout"),
("SSRF / unsafe connectors", "Host, redirects, DNS and driver options", "egress allowlists and scheme/option validation", "metadata endpoint and rebinding fixtures"),
("Unauthorized BI exports", "Download, extraction and refresh paths", "independent export/destination/caching authorization", "read-only principal export attempt"),
("Cache information leakage", "Policy-insensitive result/descriptor cache", "tenant/revision/policy keys and read reauthorization", "permission change and shared cache replay"),
("Unauthorized analytical events", "Subscriptions, payloads and webhook destinations", "recipient-specific payload policy and delivery grants", "revoked subscriber and foreign destination"),
("Resource exhaustion", "Expensive joins, fan-out DAGs, model loops and retries", "quotas, bounded retries, cancellation and admission control", "timeout, memory pressure and queue flooding"),
]
    put("08-security", "threat-model", "## Assets and adversaries\n\nProtect enterprise data, metadata, identities, credentials, definitions, analytical results, conversations and audit evidence against malicious consumers, compromised source content, untrusted extensions and operator mistakes. Deployment operators are privileged but must not receive implicit data-read authority.\n\n| Threat | Entry point | Required mitigation | Test evidence |\n|---|---|---|---|\n" + "\n".join(f"| {a} | {b} | {c} | {d} |" for a,b,c,d in threats) + "\n\n## Residual risks\n\nRevocation cannot recall externally exported bytes. Database functions, cross-source rewrites, sandbox escapes and LLM inference require technology-specific review. Deny unsupported capabilities until validated. The [open register](../13-development/open-issues-and-validation.md) tracks owners and gates.")


def requirements() -> None:
    rows = ["## Functional requirement registry", "", "Definitions live only in their owning subsystem. This registry references IDs; it does not redefine them.", "", "| Context capability | Requirement IDs | Priority |", "|---|---|---|"]
    p1 = {"bi-access-gateway", "bi-connector-framework", "scheduling"}
    p2 = {"monitoring-engine", "analytical-events", "private-marketplace", "industry-packs"}
    for slug, (code, *_) in SUBSYSTEMS.items():
        priority = "P1" if slug in p1 else "P2" if slug in p2 else "P0 minimum; later extensions as specified"
        rows.append(f"| [{title(slug)}](../05-subsystems/{slug}.md) | FR-{code}-001 through FR-{code}-003 | {priority} |")
    put("02-requirements", "functional-requirements", "\n".join(rows))
    put("02-requirements", "non-functional-requirements", """## Mandatory quality constraints

- **NFR-SEC-001:** All protected entry, execution and delivery points fail closed on unavailable identity/policy or unenforceable obligations; prove with injected outages.
- **NFR-ISO-001:** A principal cannot retrieve foreign tenant/workspace data through metadata, queue, DB, cache, artifact, result, event or conversation paths; test each surface.
- **NFR-PORT-001:** Core analytics execute without Oracle AI or an LLM; perform disconnected end-to-end runs.
- **NFR-TRACE-001:** Every successful execution resolves immutable definition revisions and emits accessible provenance plus sanitized audit correlation.
- **NFR-RES-001:** Cancellation, retries, row/time/memory/concurrency quotas and temporary-artifact cleanup are testable per runtime and cannot be bypassed by nested DAG jobs.
- **NFR-OPS-001:** Installation, upgrade, backup and restore runbooks must be rehearsed before P0 release; no deployment support claim without recorded evidence.

## Targets awaiting approval

Latency percentiles, concurrency, dataset scale, availability, retention, recovery point/time and capacity targets are intentionally unassigned. Define a reference workload and operator requirements in [capacity planning](../10-infrastructure/capacity-planning.md) before publishing numerical SLOs.""")
    put("02-requirements", "security-requirements", """## Security requirement registry

- **SEC-TENANT-001:** Bind every resource and transient artifact to verified organization/workspace scope; reject cross-scope references at ingress, dispatch and delivery.
- **SEC-POLICY-001:** Organization constraints override less restrictive workspace/user settings; deny wins and unknown attributes deny.
- **SEC-SQL-001:** Validate dialect AST, bind parameters, restrict functions/statements/sources and use read-only accounts; external AI direct SQL defaults off.
- **SEC-EXPOSE-001:** Read, export, AI exposure, BI exposure and materialization require independent decisions.
- **SEC-SECRET-001:** No raw credential appears in standard packages, jobs, logs, API errors or extension ambient state.
- **SEC-PLUGIN-001:** Enforce declared capabilities through runtime isolation/broker controls, not trust in manifests.
- **SEC-AUDIT-001:** Protected changes and analytical access outcomes retain scoped, sanitized audit evidence with integrity and access controls.
- **SEC-AI-001:** Tool execution cannot exceed caller authority; untrusted prompts/results cannot change authorization, egress or retention.

Verification procedures are authoritative in [security testing](../08-security/security-testing.md) and [threat model](../08-security/threat-model.md).""")
    put("02-requirements", "deployment-requirements", """- **DEP-001:** Deploy independently on-premise with dedicated PostgreSQL and one data plane; demonstrate installation without Oracle AI or LLM connectivity.
- **DEP-002:** Separate risky execution and background/scheduler processes from management request handlers; inspect runtime identities and quotas.
- **DEP-003:** Package target air-gap deployments using verified offline dependencies/artifacts and no mandatory external runtime calls; certification requires installation rehearsal.
- **DEP-004:** Protect metadata, logs, control channels and results under locality policy as well as raw data.
- **DEP-005:** Validate backup/restore and upgrade rollback before release using approved RPO/RTO and key recovery procedures.

Cloud/SaaS/hybrid and distributed planes are target architecture, not extra P0 topology commitments. See [deployment strategy](../10-infrastructure/deployment-strategy.md).""")
    put("02-requirements", "data-governance-requirements", """- **GOV-001:** Require distinct authorization for metadata discovery, read, sample, profile, sensitive detection, AI discovery, metadata-to-LLM, samples-to-LLM, cache, materialize and change monitoring.
- **GOV-002:** Apply row/column restrictions, masking and classification through query planning, intermediate storage and every output channel.
- **GOV-003:** Never silently label stale, partial or unknown-freshness output complete/current; apply strict, best-effort or explicitly authorized prior-result fallback.
- **GOV-004:** Sharing a model or metric preserves owner, dependency revisions and source permissions; it never creates data access.
- **GOV-005:** Direct publishing remains available where organization policy permits, with mandatory validation/security checks; human approval is not universal.

Test each permission independently and test restriction propagation across semantic queries, SQL, pipelines, tools and assistants. See [trust framework](../05-subsystems/analytical-trust-framework.md).""")
    trace = ["## P0 traceability", "", "| Requirement family | Owner specification | Acceptance evidence |", "|---|---|---|"]
    for slug, (code, *_) in SUBSYSTEMS.items():
        trace.append(f"| FR-{code}-001..003 | [{title(slug)}](../05-subsystems/{slug}.md) | AC-{code}-001..003; execute only in its declared priority |")
    trace += ["", "NFR-SEC-001, NFR-ISO-001 and SEC-* map to the negative acceptance suite in [MVP acceptance](../12-mvp/mvp-acceptance-criteria.md). NFR-PORT-001 maps to the disconnected LLM/Oracle AI scenarios. NFR-TRACE-001 and GOV-003 map to result/provenance checks. DEP-* and NFR-OPS-001 map to the [release checklist](../12-mvp/mvp-release-checklist.md). GOV-001/002/004/005 map to permission, sharing and publishing tests. NFR-RES-001 maps to cancellation/quota cases in [performance testing](../11-testing/performance-testing.md).", "", "## Evidence state", "", "All behavioral evidence is pending implementation. Foundation validation demonstrates only documentation structure, references and draft schema fixtures. A future test registry must map individual test names/results to these stable IDs; no result is inferred from this matrix."]
    put("02-requirements", "requirements-traceability", "\n".join(trace))


if __name__ == "__main__":
    raise SystemExit("Use tooling/run_initialization.py after all builder modules are present.")
