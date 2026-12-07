# Security Testing

Status: draft engineering specification; no production implementation exists.

## Objective and test design

Exercise every threat-model row through REST, MCP, assistant, BI candidate adapters and direct runtime boundaries. Include tenant/workspace isolation, SQL function side effects, permission revocation, SSRF, unsafe plugins, secret canaries, cache inference and prompt injection. Denials must create no protected output/effects and sanitized audit evidence. Unsupported adapter capabilities remain disabled.

## Fixtures and ownership

The owning context maintains synthetic positive/negative fixtures and explicit expected outcomes. No real credentials or raw enterprise records are allowed. Use unique IDs and reset test environments safely; tests must not commit/push or provision unapproved resources.

## Evidence and gate

Record environment/dependency versions, executed command, test names, expected/actual result and known skips. Link [requirements traceability](../02-requirements/requirements-traceability.md), [MVP acceptance](../12-mvp/mvp-acceptance-criteria.md) and [open validation issues](../13-development/open-issues-and-validation.md). Behavioral tests are pending product implementation.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
