# Execution Isolation

Status: draft engineering specification; no production implementation exists.

## Job confinement

Run query, analytics, extension, background and scheduler work in separate processes with audience-bound identities. Enforce lease, cancellation, row/time/CPU/memory/disk/concurrency quotas and scoped temporary storage. Do not reuse session state across tenants without reset. Restrict engine extension loading, file readers and network functions.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Kill/cancel workers, exhaust quotas, reuse pooled sessions and inject late completion; no scope leakage, orphaned secrets or falsely completed job may result.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
