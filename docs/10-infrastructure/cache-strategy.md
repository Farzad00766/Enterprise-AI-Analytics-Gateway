# Cache Strategy

Status: draft engineering specification; no production implementation exists.

## Cache safety

Valkey is a candidate, not required for correct operation. Cache descriptors, plans/results only when permitted. Keys include tenant/workspace, normalized parameters, full revision closure, freshness and effective policy fingerprint. Values carry classification, TTL and source timestamps; ACL/namespace alone is not sufficient.

Reauthorize cache reads and invalidate on policy/resource revocation. Never share sensitive assistant/conversation state across identities. Cache failure may fall back to authorized fresh execution, never broader data access or falsely current stale output.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
