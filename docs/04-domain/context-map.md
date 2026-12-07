# Context Map

Status: draft engineering specification; no production implementation exists.

## Upstream/downstream contracts

Organization and Identity supply verified membership/subject facts to Governance. Governance supplies decisions and obligations to every analytical context. Data Connectivity supplies permitted source capabilities to Catalog; Catalog supplies physical references to Semantic Modeling. Semantic Modeling supplies resolved types to Metrics and Query. Query/Pipeline supply plans to Execution; Execution supplies governed outputs to Results. Tool Management publishes pinned Query/Metric/Pipeline resources to consumers. Assistant and BI are downstream consumers, never authority sources.

## Integration patterns

Use published language for resource/result/job/event contracts and anti-corruption adapters for database dialects, LLMs and BI protocols. Management contexts share a deployment, not repositories. Configuration imports call owners. See [context map diagram](../14-diagrams/domain-context-map.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
