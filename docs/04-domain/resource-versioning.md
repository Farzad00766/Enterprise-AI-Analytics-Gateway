# Resource Versioning

Status: draft engineering specification; no production implementation exists.

## Proposed automatic snapshot semantics

Track meaningful definition changes with immutable revision IDs and optimistic edit versions. Determine snapshot triggers per resource owner; do not snapshot transient editor layout as a business revision unless it changes executable semantics. Publication pins a validated revision and full dependency closure.

## Comparison and rollback

Compare normalized definitions and references, excluding secrets and volatile metadata. Authorized rollback creates a new revision or publication selection with audit context and compatibility validation. Historical execution records retain the original revision IDs. Automatic revision cadence/concurrency is proposed in [ADR-041](../adr/ADR-041-automatic-resource-versioning.md), not a finalized database design.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
