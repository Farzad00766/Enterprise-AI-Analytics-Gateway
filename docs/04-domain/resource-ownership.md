# Resource Ownership

Status: draft engineering specification; no production implementation exists.

## Required fields and responsibilities

Every managed resource has an owning context, organization, optional workspace and accountable user/group/service owner. The organization is immutable after creation; moves across organizations require explicit export/import with new authorization and identifiers. Workspace transfer, where supported, requires validating every dependency and sharing grant.

## Ownership is not data permission

The owner may only edit/publish/read when separately authorized. Administrators do not automatically read enterprise rows. Owner deletion requires reassignment or controlled archival; do not orphan active tools. Resource-level grants are evaluated with current memberships and organization constraints.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

Phase 1 ownership now has explicit tenant and platform variants, owner/creator references, timestamps, scope-dependent workspace requirements and sharing bindings. Visibility, publication and consumer access do not grant authorization. See [authoritative details](../06-contracts/platform-foundation.md).
