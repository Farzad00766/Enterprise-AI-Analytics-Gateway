# On Premise Deployment

Status: draft engineering specification; no production implementation exists.

## Required operator runbook

Inventory approved hosts, OS/runtime, storage, identity, network routes, certificates and secret backend. Obtain artifacts with integrity/SBOM evidence, validate configuration, initialize dedicated state, bootstrap an authorized administrator through a protected one-time procedure and remove bootstrap authority.

Verify health, isolation, source read-only behavior, LLM-disabled analytics and audit before admitting users. Document upgrade, certificate/key rotation, backup, restore, incident response and artifact cleanup. Hardware sizing and installation support matrix await capacity validation; no minimum requirements are invented.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
