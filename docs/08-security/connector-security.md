# Connector Security

Status: draft engineering specification; no production implementation exists.

## Source and destination safety

Validate allowed schemes, hosts, ports, TLS and driver options; reject arbitrary DSNs/options that activate unsafe file/extension/network behavior. Resolve DNS under egress controls and defend rebinding, loopback/link-local/metadata-service access and redirects. Database source credentials are read-only; outbound analytical destinations have separate contracts and identities.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Test SSRF through connection tests, discovery endpoints, redirect chains and DNS changes; driver error messages must not disclose secrets or topology.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
