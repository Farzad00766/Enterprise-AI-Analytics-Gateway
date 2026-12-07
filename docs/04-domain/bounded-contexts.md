# Bounded Contexts

Status: draft engineering specification; no production implementation exists.

## Ownership inventory

| Context | Class | Aggregate roots | Entities / value objects | Domain service | Consumes via ports |
|---|---|---|---|---|---|
| Semantic Modeling | Core | SemanticModel | Entity, Attribute, Relationship / Cardinality, Grain | validate mappings and resolve shared revisions | Business Metrics, Data Catalog |
| Business Metrics | Core | Metric | MetricDependency / Formula, Unit, TimeGrain | validate expression and aggregation semantics | Semantic Modeling |
| Analytical Query | Core | SavedQuery | QueryParameter / LogicalExpression, Dialect | normalize and plan governed queries | Semantic Modeling, Business Metrics, Data Governance |
| Analytics Pipeline | Core | Pipeline | Node, Edge / PortType, NodeConfiguration | validate DAG/type compatibility | Analytical Query, Execution Management |
| AI Tool Management | Core | AnalyticalTool, MCPEndpoint | PublicationBinding / InputSchema, ExposurePolicy | resolve tool discovery/invocation | Analytical Query, Analytics Pipeline, Data Governance |
| Intelligence Monitoring | Core | Monitor, EventSubscription | Evaluation, Delivery / Threshold, DeduplicationKey | evaluate analytical conditions and classify events | Business Metrics, Execution Management, Result Management |
| Data Connectivity | Supporting | Connection, ConnectorDefinition | ConnectionTest / SecretReference, CapabilitySet | test scoped connectivity | Secret Management, Data Governance |
| Data Catalog | Supporting | CatalogAsset, DiscoveryRun | ColumnObservation / SourcePath, Classification | reconcile schema observations | Data Connectivity, Data Governance |
| Data Governance | Supporting | Policy, SharingGrant | Rule / Decision, Obligation | combine constraints and deny precedence | Identity Management, Organization Management |
| Execution Management | Supporting | ExecutionJob, Schedule | Attempt, Lease / PlanReference, ResourceBudget | dispatch, cancel and lease jobs | Data Governance, Result Management |
| Extension Management | Supporting | Extension, Installation | Artifact / VersionRange, CapabilityGrant | verify integrity and compatibility | Secret Management, Data Governance |
| BI Integration | Supporting | BIPublication | RefreshRun / ExportDestination | authorize extraction and refresh | Result Management, Data Governance |
| AI Assistant | Supporting | Assistant, Conversation | Message, Evidence / ModelConfig, Retention | govern context and tool proposals | AI Tool Management, Result Management, Data Governance |
| Result Management | Supporting | AnalyticalResult, ManagedDataset | Artifact, Page / QualityAssessment, Provenance | validate output and authorize delivery | Execution Management, Data Governance |
| Configuration Management | Supporting | ImportPlan, ResourcePackage | Conflict / ReferenceMapping, SchemaVersion | preview dependencies and import through owners | all resource-owner facades |
| Identity Management | Generic | Identity, ServiceAccount | Session / SubjectId, Issuer | validate credentials and token bindings | Secret Management |
| Organization Management | Generic | Organization, Workspace | Membership, Group / ScopeId, Ownership | enforce organization/workspace membership | Identity Management |
| Secret Management | Generic | SecretBinding | Rotation / SecretReference, LeaseHandle | broker least-privilege secret resolution | Data Governance |
| Audit Management | Generic | AuditPartition | AuditRecord / CorrelationId, IntegrityDigest | append protected audit facts | trusted event contracts only |
| Deployment Management | Generic | Deployment, DataPlaneRegistration | Upgrade / Locality, ContractVersion | validate inventory and runtime compatibility | Observability, Secret Management |
| Licensing | Generic | Entitlement | LicenseGrant / FeatureCode, Validity | evaluate offline-compatible entitlements if adopted | Deployment Management; commercial model unresolved |
| Observability | Generic | TelemetryConfiguration | ExportRoute / RedactionPolicy | redact and route operational telemetry | Data Governance, Deployment Management |

## Application and persistence rules

Each context exposes commands/queries through an application facade. Use an owned repository interface per aggregate root and a unit-of-work port; repository implementations belong to infrastructure. No other context may query those tables directly. A command commits one owning aggregate plus its outbox/audit intent atomically. Multi-aggregate invariants require an explicitly documented application transaction, never an assumed global unit of work.

Membership, authorization and revision compatibility require strong validation before accepting protected commands. Search indexes, catalogue observations, telemetry and event projections may be eventually consistent but cannot grant authority. Re-evaluate policy against authoritative current attributes, not stale projections.

Context events identify their owner and immutable IDs. Consumers are idempotent; use after-commit outbox delivery, bounded retry and reconciliation. Do not couple domain event classes to Celery or broker message formats.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
