# Domain Model

Status: draft engineering specification; no production implementation exists.

## Model distinctions

Tenant scope is a value object containing organization and optional workspace; it is not supplied as trusted authority by a browser. Ownership identifies accountable subject/group and context. RevisionReference identifies resource ID plus immutable revision. SourceCapability describes supported behavior but does not confer permission.

## Aggregate invariants

Organization cannot contain a workspace from another organization. A metric cannot reference a foreign or inaccessible semantic revision. A pipeline cannot contain cycles or incompatible ports. A tool cannot target mutable executable state or grant source privileges. An execution cannot change its requested revision closure after dispatch. A result cannot be delivered without current output authorization.

The [inventory](bounded-contexts.md) defines aggregate roots, services and repository boundaries. Executable DSL types are product-owned; ORM and engine objects are adapters.

## Application ports and domain events

These are proposed interface names, not implemented classes. Repository methods accept the owning scope and expected aggregate version. Consumers receive DTOs/IDs, never an owning aggregate instance or ORM session.

| Context | Application service / principal operation | Repository interfaces | Owned event | Transaction / consistency |
|---|---|---|---|---|
| Semantic Modeling | SemanticModelService.validate/publish | SemanticModelRepository | SemanticRevisionPublished | Snapshot plus publication pointer; validate dependency closure before commit |
| Business Metrics | MetricService.define/validate | MetricRepository | MetricRevisionPublished | Metric revision atomic; referenced semantic snapshot immutable |
| Analytical Query | QueryService.plan/submit; SavedQueryService.save | SavedQueryRepository | SavedQueryRevisionPublished | Saved query local transaction; job handoff deduplicated separately |
| Analytics Pipeline | PipelineService.validate/publish | PipelineRepository | PipelineRevisionPublished | DAG and revision stored together; runtime attempts outside authoring transaction |
| AI Tool Management | ToolService.publish; EndpointService.bind | AnalyticalToolRepository, MCPEndpointRepository | ToolPublicationChanged | Bind validated targets; discovery projections eventual, invocation checks current authority |
| Intelligence Monitoring | MonitorService.evaluate; EventDeliveryService.deliver | MonitorRepository, SubscriptionRepository | ConditionObserved, EventDeliveryFailed | Evaluation/dedup state atomic; recipient delivery retryable, not exactly once |
| Data Connectivity | ConnectionService.test/configure | ConnectionRepository, ConnectorDefinitionRepository | ConnectionChanged | Local definition transaction; source test outside database write transaction |
| Data Catalog | DiscoveryService.start; CatalogService.reconcile | CatalogAssetRepository, DiscoveryRunRepository | SourceSchemaObserved, SchemaDriftDetected | Asset observations reconcile by source/version; drift projection may be eventual |
| Data Governance | PolicyService.evaluate; SharingService.grant/revoke | PolicyRepository, SharingGrantRepository | PolicyChanged, SharingRevoked | Authoritative grants atomic; revocation cannot rely solely on eventual cache events |
| Execution Management | ExecutionService.submit/cancel; DispatchService.lease | ExecutionJobRepository, ScheduleRepository | JobAccepted, ExecutionCompleted | State/lease compare-and-swap; terminal completion belongs to current attempt |
| Extension Management | ExtensionService.verify/install/quarantine | ExtensionRepository, InstallationRepository | ExtensionQuarantined | Install commits after verified evidence; external artifact staging recoverable |
| BI Integration | BIPublicationService.publish; ExtractionService.start | BIPublicationRepository | ExtractionRequested | Publication atomic; downstream transfer audited with partial failure states |
| AI Assistant | AssistantService.configure; ConversationService.append | AssistantRepository, ConversationRepository | ConversationExpired | Message scope validated atomically; provider round-trip outside DB transaction |
| Result Management | ResultService.accept/read/expire | AnalyticalResultRepository, ManagedDatasetRepository | ResultReady, ResultExpired | Manifest visible after validated artifact commit; reconcile orphan uploads |
| Configuration Management | ConfigurationService.preview/apply | ImportPlanRepository, ResourcePackageRepository | ImportPlanApplied | Preview binds request digest; apply uses owner transactions and explicit compensation |
| Identity Management | IdentityService.authenticate; ServiceAccountService.rotate | IdentityRepository, ServiceAccountRepository | IdentityDisabled | Credential/session changes atomic; external issuer verification is a port |
| Organization Management | OrganizationService.create; WorkspaceService.addMember | OrganizationRepository, WorkspaceRepository | MembershipChanged | Membership plus version/audit intent atomic; authoritative facts for privilege checks |
| Secret Management | SecretBroker.resolve/revoke | SecretBindingRepository | SecretBindingRevoked | References/lease metadata only; backend resolution independently authorized |
| Audit Management | AuditService.append/read | AuditPartitionRepository | AuditGapDetected | Durable append; privileged source intent participates in owning outbox transaction |
| Deployment Management | DeploymentService.registerPlane/planUpgrade | DeploymentRepository, DataPlaneRegistrationRepository | PlaneRegistrationChanged | Inventory version atomic; admission rechecks allowed locality/capabilities |
| Licensing | EntitlementService.evaluate (only if adopted) | EntitlementRepository | EntitlementChanged | Offline local entitlement snapshot; commercial model unresolved |
| Observability | TelemetryService.route/redact | TelemetryConfigurationRepository | TelemetryRouteChanged | Routing configuration atomic; signal delivery best effort, never substitutes for audit |

## Invariant tests by boundary

Repository tests reject unscoped calls and conflicting versions. Domain tests require no adapters. Application tests inject policy/secret/execution failures and verify no event escapes a rolled-back change. Adapter tests prove persistent scope predicates, RLS context reset and event deduplication. No global transaction spans an external source, LLM or BI destination.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
