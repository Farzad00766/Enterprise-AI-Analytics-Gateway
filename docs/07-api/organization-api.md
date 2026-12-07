# Organization API

Status: draft engineering specification; no production implementation exists.

## Ownership and routes

Owner: Organization Management. Proposed operations: `POST /api/v1/organizations; GET /api/v1/organizations; POST /api/v1/organizations/{orgId}/members`.

## Payload and result

organization or membership command → versioned organization/member view. Validate against the [contract catalogue](../06-contracts/contract-conventions.md) and resource-specific schemas before application validation. List/read response DTOs must omit secret references where even their identifiers are restricted.

## Authorization and invariants

Create requires platform create authority; list filters authorized organizations and never enumerates foreign memberships. Tenant/workspace and referenced-revision checks precede effects. Return filtered results; never rely on route visibility as enforcement.

## Error, concurrency and audit behavior

Use [API conventions](api-conventions.md). Invalid shape/reference yields sanitized validation/not-found errors, stale edit versions yield conflict, unavailable policy fails closed. Record actor, scope, action, resource/revision, decision, outcome and correlation. Do not expose hidden resource names or underlying driver messages.

## Contract acceptance

For each operation test valid scoped input, malformed/unknown fields, foreign ID, revoked permission, repeated mutation key and unavailable dependency. Assert no protected effect/output on denial. Exact OpenAPI bodies and protocol fixtures must be reviewed before implementation; this page is not a running API.


## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Canonical Phase 1 transport contract

The [OpenAPI draft](../../packages/contracts/openapi/platform-foundation.yaml) owns exact operation IDs, request/response shapes, authentication, scope/authorization, audit, pagination/filtering, correlation, idempotency, concurrency and operation-specific errors. JSON Schema owns shared data shapes; this page owns semantic rationale only. Future handlers/models must generate from or parity-test against those artifacts. Internal PDP/TenantContext/secret-resolution DTOs are not public client authority. Secret metadata management never returns values. Public policy preview accepts a server-owned synthetic fixture ID, not arbitrary subjects/roles.
