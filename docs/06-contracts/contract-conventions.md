# Contract Conventions

Status: draft engineering specification; no production implementation exists.

## Normative draft conventions

JSON Schema Draft 2020-12 is the structural baseline; all contracts are unimplemented `v1alpha1` drafts. JSON uses camelCase, UTF-8, UTC RFC3339 timestamps and explicit IDs. Resource references always pair resourceId with immutable revision for executable dependencies. Tenant identity is verified server-side and never inferred from schema-valid metadata.

Known fields are closed using additionalProperties=false, except explicitly dynamic row/input/schema objects. Validate nested input/output schemas with the JSON Schema validator and then enforce referential integrity, authorization, quotas and classification in application services. Common envelope validation alone never validates a kind-specific spec.

## Transport and compatibility

Use sanitized stable errors and opaque scoped pagination. Breaking draft changes require revision notes and updated fixtures; stable contracts later require versioned migration and compatibility tests. No SDK/spec version or protocol compatibility is approved by these drafts.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

Phase 0.1 reuses fragment definitions instead of parallel DTO schemas. Unknown security fields reject; nullable fields are explicit. Draft additions preserve legacy examples; legacy untyped policy obligation fixtures were migrated to structured obligations. Before stable release, schema change review must specify version/migration/backward-compatibility tests. No runtime database migration is claimed. See [authoritative details](schema-inventory.md).
