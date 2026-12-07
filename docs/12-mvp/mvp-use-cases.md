# Mvp Use Cases

Status: draft engineering specification; no production implementation exists.

## Release journeys

Administrator bootstraps identity/membership and policies; engineer configures and discovers a read-only SQL source; analyst visually defines semantic model/metric, queries and builds a DAG; publisher creates a tool/endpoint; external client invokes with independent identity; business user obtains evidence-based assistant results and inspects tables/charts/provenance; auditor verifies decisions.

The [ordered 22-step scenario](mvp-acceptance-criteria.md) is normative acceptance coverage. A successful privileged demo is insufficient: use distinct least-privilege personas and a second tenant, repeat denied operations and disconnect LLM/Oracle AI independently.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
