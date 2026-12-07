# Platform Foundation schema definitions

`foundation.schema.json` groups reusable Phase 1 value/wire contracts under `$defs`; it is not a shared database domain or universal resource table. The root validates TenantContext by default. Import specific definitions using local fragment references. Explicit PlatformContext and PlatformResourceOwnership cannot be confused with missing tenant metadata.

Owners and application invariants are in [Platform Foundation](../../docs/06-contracts/platform-foundation.md). Roles, membership, scope consistency, trusted claims and secret/audit semantics need application checks beyond shape validation. Internal tenant/delegation/secret handles are never accepted as public authorization authority. The [inventory](../inventory.json) and [fixture map](../../examples/schema-map.json) track coverage. No runtime model or credential provider is implemented.
