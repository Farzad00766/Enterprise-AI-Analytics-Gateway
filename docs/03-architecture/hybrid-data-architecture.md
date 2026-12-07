# Hybrid Data Architecture

Status: draft engineering specification; no production implementation exists.

## Virtual access

Default to authorized live queries, native execution and pushdown. Optional controlled SQL uses the same policy pipeline. Federation needs explicit source/dialect/operator compatibility and transfer permission; unsupported combinations are rejected rather than silently copied.

## Managed storage

Cache, materialized datasets, analytical snapshots, temporary artifacts and precomputed metrics are opt-in per policy. Scope encryption/keys, paths, retention and deletion to organization/workspace and classification. External operational sources remain read-only; internal analytical writes use separate credentials/capabilities.

## Freshness and invalidation

Cache keys include revision closure, parameters, source freshness and effective policy fingerprint. Recheck access before read; policy revocation invalidates permits even if bytes remain cached. Display unknown/stale/partial status and approved fallback provenance.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
