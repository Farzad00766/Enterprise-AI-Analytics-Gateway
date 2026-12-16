# Authentication API

Status: draft engineering specification; no production implementation exists.

## Ownership and routes

FP-004 adds the [controlled browser profile](../../packages/contracts/openapi/controlled-identity.yaml)
for local login, canonical `/api/v1/auth/me` and logout. Its Principal DTO is reused
from the general draft; cookie/Origin/CSRF and FP-002 error/UUID transport bindings
are explicitly profile-specific, not implicit changes to unrelated draft operations.
The [FP-004 specification](../13-development/fp-004-identity-session.md) describes
the Owner-authorized controlled composition and its non-production limitations.

Owner: Identity Management. Canonical Phase 1 identity-read operations are `GET /api/v1/auth/me`, `/api/v1/auth/organizations` and `/api/v1/auth/workspaces`; organization-scoped service-account routes are in OpenAPI. Local login/logout/token/bootstrap transport payloads remain gated by VAL-016 and are not falsely specified as implemented or covered by the current management OpenAPI. Their security behavior is normative in the [bootstrap specification](../08-security/local-identity-bootstrap.md).

## Payload and result

issuer/session input → verified identity and scoped memberships. Validate against the [contract catalogue](../06-contracts/contract-conventions.md) and resource-specific schemas before application validation. List/read response DTOs must omit secret references where even their identifiers are restricted.

## Authorization and invariants

Authentication endpoints have explicit rate/replay protection; no public organization-admin enrollment. Tenant/workspace and referenced-revision checks precede effects. Return filtered results; never rely on route visibility as enforcement.

## Error, concurrency and audit behavior

Use [API conventions](api-conventions.md). Invalid shape/reference yields sanitized validation/not-found errors, stale edit versions yield conflict, unavailable policy fails closed. Record actor, scope, action, resource/revision, decision, outcome and correlation. Do not expose hidden resource names or underlying driver messages.

## Contract acceptance

For each operation test valid scoped input, malformed/unknown fields, foreign ID, revoked permission, repeated mutation key and unavailable dependency. Assert no protected effect/output on denial. Exact OpenAPI bodies and protocol fixtures must be reviewed before implementation; this page is not a running API.


## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Canonical Phase 1 transport contract

The [OpenAPI draft](../../packages/contracts/openapi/platform-foundation.yaml) owns exact operation IDs, request/response shapes, authentication, scope/authorization, audit, pagination/filtering, correlation, idempotency, concurrency and operation-specific errors. JSON Schema owns shared data shapes; this page owns semantic rationale only. Future handlers/models must generate from or parity-test against those artifacts. Internal PDP/TenantContext/secret-resolution DTOs are not public client authority. Secret metadata management never returns values. Public policy preview accepts a server-owned synthetic fixture ID, not arbitrary subjects/roles.
