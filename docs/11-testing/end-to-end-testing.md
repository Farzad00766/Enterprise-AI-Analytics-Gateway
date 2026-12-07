# End To End Testing

Status: draft engineering specification; no production implementation exists.

## Objective and test design

Automate the Balanced MVP journey through actual UI and public APIs once implemented. Use a synthetic read-only source, two organizations/workspaces and multiple roles. Run with a deterministic test LLM adapter for policy/evidence assertions plus a separately validated real provider adapter; repeat core journey with LLM and Oracle AI absent. Never modify application source to complete the user journey.

## Fixtures and ownership

The owning context maintains synthetic positive/negative fixtures and explicit expected outcomes. No real credentials or raw enterprise records are allowed. Use unique IDs and reset test environments safely; tests must not commit/push or provision unapproved resources.

## Evidence and gate

Record environment/dependency versions, executed command, test names, expected/actual result and known skips. Link [requirements traceability](../02-requirements/requirements-traceability.md), [MVP acceptance](../12-mvp/mvp-acceptance-criteria.md) and [open validation issues](../13-development/open-issues-and-validation.md). Behavioral tests are pending product implementation.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
