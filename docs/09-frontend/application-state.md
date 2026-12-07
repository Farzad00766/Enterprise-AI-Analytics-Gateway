# Application State

Status: draft engineering specification; no production implementation exists.

## State ownership

Server owns identity, memberships, policy, revisions and job/result state. Client stores transient editor drafts, selection, layout and scoped server-query caches. Separate editable drafts from immutable published snapshots. Avoid persisting sensitive results or conversation content to browser storage by default.

Use organization/workspace/subject/policy context in cache keys; cancel and evict on scope or identity changes. Optimistic editing needs version/conflict handling; do not optimistically mark a resource published or grant a permission. Poll/stream jobs with cancellation and sanitized errors.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
