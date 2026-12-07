# Network Security

Status: draft engineering specification; no production implementation exists.

## Governed communication

Separate browser ingress, management/runtime control, sources, broker/storage, secrets and external LLM/BI/event egress. Authenticate service peers with approved channel and workload identity design; mTLS and signed scoped jobs are candidates requiring validation. Egress is destination/capability allowlisted and classification-aware; no unrestricted plugin network.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Exercise expired/wrong-audience credentials, replayed jobs, denied destinations and air-gap mode. Verify logs/control metadata obey locality, not only raw data.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
