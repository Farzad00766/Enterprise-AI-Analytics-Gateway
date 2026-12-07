# Packages

Status: engineering foundation only.

- [domain](domain/README.md): Pure bounded-context aggregates, value objects, domain services and events.
- [contracts](contracts/README.md): Transport-neutral DTOs, versioned schemas and error/result definitions.
- [application](application/README.md): Use cases, unit-of-work ports, authorization orchestration and context facades.
- [semantic-engine](semantic-engine/README.md): Physical/logical/business semantic resolution and validation.
- [metrics-engine](metrics-engine/README.md): Metric expression validation, grain and dimensional compatibility.
- [query-engine](query-engine/README.md): Normalize requests and compile engine-independent logical analytical representation.
- [pipeline-engine](pipeline-engine/README.md): Validate and plan typed analytical DAGs.
- [policy-engine](policy-engine/README.md): Central decision port, obligations and policy combining rules.
- [execution-engine](execution-engine/README.md): Plan and job contracts plus engine adapter interfaces.
- [result-engine](result-engine/README.md): Governed result normalization, quality and provenance assembly.
- [connector-sdk](connector-sdk/README.md): Separate inbound source and outbound analytical destination interfaces.
- [analytics-sdk](analytics-sdk/README.md): Typed algorithm and pipeline-node authoring interfaces.
- [extension-sdk](extension-sdk/README.md): Manifest, lifecycle and isolated capability interfaces.
- [ai-provider-sdk](ai-provider-sdk/README.md): Provider-neutral LLM request/response and cancellation interfaces.
- [bi-connector-sdk](bi-connector-sdk/README.md): Governed dataset/metric export adapter interfaces.
- [configuration-engine](configuration-engine/README.md): Portable resource validation, dependency preview and import planning.
- [shared-ui](shared-ui/README.md): Accessible presentational components and design tokens.

See [dependency rules](../docs/13-development/dependency-rules.md). No runnable services are created by these directory boundaries.
