# Deployment Strategy

Status: draft engineering specification; no production implementation exists.

## Packaging stages

P0 targets standalone dedicated on-premise deployment with one data plane. Compose/OCI packaging is proposed after dependency and isolation PoCs; no runnable Compose deployment exists now. Cloud/SaaS/hybrid and Kubernetes need separate operational validation.

Pin image digests, dependencies, migrations, secrets bindings and configuration schemas. Preflight checks detect unsupported versions, missing credentials, insufficient quotas, network/locality conflicts and incomplete backup policy. Upgrades must support recoverable rollback without rewriting immutable revisions.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
