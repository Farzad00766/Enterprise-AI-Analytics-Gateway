# Resource Sharing

Status: draft engineering specification; no production implementation exists.

## Sharing rules

Organization-owned resources may be granted to specific workspaces/groups. Workspace-private resources remain private until an authorized sharing operation exists. Sharing keeps original ownership, pins dependency revisions and cannot bypass source/read/export/AI exposure controls. P0 sharing stays within an organization; cross-organization sharing is not implicitly supported.

## Dependency validation

Publishing a shared metric requires accessible semantic dependencies and permitted source mappings for the consumer scope. A workspace extension records base revision, local changes and owner; it cannot overwrite the organization model. Revocation takes effect at discovery, execution and result delivery even if caches have old descriptors.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

SharingGrant references pinned revisions within one organization and cannot weaken source/output or inherited organization policy. Version/revocation changes reauthorize execution and result reads. See [authoritative details](../06-contracts/platform-foundation.md).
