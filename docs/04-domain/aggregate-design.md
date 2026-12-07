# Aggregate Design

Status: draft engineering specification; no production implementation exists.

## Transactions

An aggregate repository saves its version with compare-and-swap semantics. A stale version produces conflict and no partial mutation. Revision creation and publication pointer updates must preserve referenced snapshot consistency within the owning transaction. ExecutionJob transitions are leased and monotonic; terminal attempts cannot be overwritten by late workers.

## Cross-context consistency

Resolve reference existence/scope and policy before accepting a command. Keep resource IDs plus revisions, not cross-context entity object graphs. Commit owned changes and outbox/audit intent atomically; downstream projection updates are idempotent and eventual. Revocation checks must consult current authority even when resource events are delayed.

## Failure test

Inject repository conflict and outbox delivery duplication; assert no second revision publication, privilege grant or logical job completion is created.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
