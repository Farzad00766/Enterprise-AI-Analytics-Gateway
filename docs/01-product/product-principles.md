# Product Principles

Status: draft engineering specification; no production implementation exists.

## Required principles

- Independent by Design; Integrated by Standards; Analytics-Only by Design; Extensible by Architecture.
- Governance by Configuration, Not by Imposition; AI-Optional; LLM-Agnostic; API-First; Contract-First.
- Semantic-First; Engine-Agnostic; Security by Design; Secure by Default; Least Privilege; Default Deny; Explicit Authorization; Defense in Depth.
- Tenant Isolation; Data Sovereignty; Separation of Duties; Open Standards First; Configuration as Code; Portable Resource Definitions; Deployment Flexibility.

## Applying principles

Domain models must not import engine/provider/transport types. Every cross-boundary call carries verified identity and enforces current policy. Governance modes may add configured approval, but cannot impose mandatory approval everywhere or remove structural/security checks. Evaluate tradeoffs in an ADR and link acceptance evidence; principles do not substitute for executable controls.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
