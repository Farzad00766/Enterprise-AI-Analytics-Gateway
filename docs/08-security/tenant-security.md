# Tenant Security

Status: draft engineering specification; no production implementation exists.

## Isolation enforcement

Bind tenant context from authenticated membership, not arbitrary headers. Scope repositories and database RLS; use non-bypass roles and transaction-local context with pool reset. Include scope in jobs, secrets, object paths, cache keys, logs, audit, events and conversations. Dedicated customer deployment does not remove organization/workspace isolation requirements.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Replay identifiers/cursors/job messages across organizations and workspaces, including pooled connections after context switches; all foreign reads/writes must fail.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
