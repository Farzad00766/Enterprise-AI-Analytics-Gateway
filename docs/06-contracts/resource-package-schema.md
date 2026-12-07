# Resource Package Schema

Status: draft engineering specification; no production implementation exists.

## Manifest and import contract

A ResourcePack manifest lists relative resource paths, pinned resource references, digests, dependencies, required secret bindings and a false containsBusinessData assertion. The [schema](../../schemas/resources/resource-package.schema.json) is a draft refinement, not a fully implemented archive format. Zero-digest examples are explicitly synthetic and must fail real integrity verification.

Preview resolves dependencies and resource ID mapping, detects cycles/conflicts, validates schema migrations and checks all owner permissions/publishing policies. Reject traversal/absolute paths, symlinks, archive bombs, unexpected executable content and embedded secrets. User chooses a conflict strategy before apply; no hidden overwrite.

Apply through owning contexts, with explicit per-context transactions and compensation/reconciliation plan for multi-context imports. Atomicity across all resources remains an open decision; do not claim a distributed transaction. No plaintext secrets, tokens, private keys or raw enterprise data may be bundled.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
