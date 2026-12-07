# Versioning Contract

Status: draft engineering specification; no production implementation exists.

## Separate version axes

apiVersion identifies resource schema semantics; immutable revision identifies a definition snapshot; optimistic edit version protects concurrency; publication points at a revision; engine/algorithm/connector version identifies implementation provenance. Do not equate any of these with a product release version.

Draft alpha changes may break only with review, changelog, fixture updates and migration notes. Stable major versions require explicit backward-compatibility policy and consumer tests. Reject unknown versions rather than silently reinterpret them. Migrations never copy secret values or bypass current import/publishing permissions; reproducible executions retain original revisions.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
