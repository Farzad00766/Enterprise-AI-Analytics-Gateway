# Security Architecture

Status: draft engineering specification; no production implementation exists.

## Trust boundaries

Untrusted browsers/consumers enter authenticated adapters; management, execution, extensions, sources, secret providers and external egress have separate identities. Central decisions produce enforceable obligations at platform, organization, workspace, resource, data, execution and output layers. Encrypt approved channels, minimize data transfer and fail closed on missing policy or unsupported obligations.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Exercise ingress, dispatch, engine and delivery checks independently; a permit at one boundary must not disable later checks.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
