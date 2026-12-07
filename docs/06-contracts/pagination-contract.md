# Pagination Contract

Status: draft engineering specification; no production implementation exists.

## Scoped opaque cursors

Page metadata contains hasMore and nextCursor; terminal pages use false/null. Cursors bind organization/workspace, subject or effective policy fingerprint, query/result identity, sort/snapshot and expiry. Integrity-protect cursor contents and reject tampering, foreign scope or stale authorization.

Never expose database offsets or internal object paths as authority. Stable result snapshots avoid changing rows between pages; live query pagination requires explicitly documented consistency. Every page rechecks output policy, masking and result retention. Page size is bounded by caller and deployment limits.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
