# Integration Testing

Status: draft engineering specification; no production implementation exists.

## Objective and test design

Use disposable approved PostgreSQL/SQL Server/Oracle fixtures with read-only source identities and separate management roles. Test RLS pool reuse, migrations, driver cancellation, outbox atomicity, broker redelivery, storage cleanup and secret broker grants. Exact driver/server version matrices require PoCs; never run against customer production databases.

## Fixtures and ownership

The owning context maintains synthetic positive/negative fixtures and explicit expected outcomes. No real credentials or raw enterprise records are allowed. Use unique IDs and reset test environments safely; tests must not commit/push or provision unapproved resources.

## Evidence and gate

Record environment/dependency versions, executed command, test names, expected/actual result and known skips. Link [requirements traceability](../02-requirements/requirements-traceability.md), [MVP acceptance](../12-mvp/mvp-acceptance-criteria.md) and [open validation issues](../13-development/open-issues-and-validation.md). Behavioral tests are pending product implementation.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
