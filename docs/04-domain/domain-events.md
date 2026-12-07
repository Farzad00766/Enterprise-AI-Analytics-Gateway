# Domain Events

Status: draft engineering specification; no production implementation exists.

## Event inventory

Organization Management emits MembershipChanged; Catalog emits SourceSchemaObserved/SchemaDriftDetected; Semantic emits SemanticRevisionPublished; Metrics emits MetricRevisionPublished; Pipeline emits PipelineRevisionPublished; Tool Management emits ToolPublicationChanged; Execution emits JobAccepted/ExecutionCompleted/ExecutionFailed; Results emits ResultExpired; Governance emits PolicyChanged/SharingRevoked; Extension Management emits ExtensionQuarantined.

## Reliability and confidentiality

Owned state and outbox intent commit together. Consumers deduplicate by event ID and aggregate version; out-of-order events cannot overwrite newer projections. Internal domain events carry scoped identifiers, not raw data. Externally delivered analytical events are a different governed contract and require recipient-specific payload filtering. Policy revocation cannot wait for an eventually consistent event projection.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
