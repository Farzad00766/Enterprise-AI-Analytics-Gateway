# Object Storage

Status: draft engineering specification; no production implementation exists.

## Analytical artifacts

Use an S3-compatible port for result artifacts, snapshots and permitted materializations. Actual storage implementation remains unresolved. Scope bucket/prefix, encryption context, lifecycle and access grants; opaque IDs resolve through Result Management. Public buckets and stable ungoverned download URLs are forbidden.

Authorize every artifact/page/export access and enforce retention/deletion. Temporary paths must not survive cancellation indefinitely. Verify versioning, multipart cleanup, digest integrity and restore behavior with the selected implementation before compatibility claims.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
