# Extension Manifest

Status: draft engineering specification; no production implementation exists.

## Integrity and compatibility

The [manifest schema](../../schemas/extensions/extension-manifest.schema.json) records stable resource ID, semantic version, category, executable flag, API compatibility, capabilities, input/output schemas, permissions, limits, integrity/signature reference and installation state. The all-zero digest and synthetic signature reference in the example are shape fixtures only, not verified packages.

Verify actual bytes, trusted signer and compatible platform/SDK versions before install. Installation state is authoritative server state and cannot be self-granted by importing installed=true equivalents. No-Code resource packs do not become executable permission grants; Low-Code/Pro-Code require enforced isolation. Update/rollback revalidates trust, dependencies and authorization.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
