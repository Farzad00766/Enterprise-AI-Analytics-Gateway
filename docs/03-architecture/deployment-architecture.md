# Deployment Architecture

Status: draft engineering specification; no production implementation exists.

## P0 topology

Dedicated enterprise deployment, dedicated PostgreSQL instance, multiple logical organizations/workspaces and one data plane. Operators supply approved OIDC/local identity and secret-provider configuration. No Oracle AI or LLM service is required for baseline operation.

## Target modes

Standalone on-premise, air-gapped, cloud, SaaS, hybrid and multiple distributed data planes share versioned registration/job/result interfaces. Air-gap requires offline artifacts, models where used, signatures, SBOMs and no required license/telemetry network call. Kubernetes is future packaging, not an MVP dependency.

## Locality

Raw data, copied artifacts, metadata, logs, prompts, control traffic and results each need authorized locality. Register plane capabilities and jurisdiction attributes and reject routing that violates classification. See [topology](../14-diagrams/deployment-topology.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
