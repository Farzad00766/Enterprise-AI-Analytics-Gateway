# Query API

Status: draft engineering specification; no production implementation exists.

## Ownership and routes

Owner: Analytical Query. Proposed operations: `POST /api/v1/workspaces/{workspaceId}/queries/semantic; POST /api/v1/workspaces/{workspaceId}/queries/sql; POST /api/v1/workspaces/{workspaceId}/saved-queries`.

## Payload and result

semantic DSL or SQL request {connectionRef,dialect,sql,parameters,limits} → result or execution reference. Validate against the [contract catalogue](../06-contracts/contract-conventions.md) and resource-specific schemas before application validation. List/read response DTOs must omit secret references where even their identifiers are restricted.

## Authorization and invariants

SQL requires explicit sql.execute and AST enforcement; external AI default deny. Same row/column and output policy applies to both routes. Tenant/workspace and referenced-revision checks precede effects. Return filtered results; never rely on route visibility as enforcement.

## Error, concurrency and audit behavior

Use [API conventions](api-conventions.md). Invalid shape/reference yields sanitized validation/not-found errors, stale edit versions yield conflict, unavailable policy fails closed. Record actor, scope, action, resource/revision, decision, outcome and correlation. Do not expose hidden resource names or underlying driver messages.

## Contract acceptance

For each operation test valid scoped input, malformed/unknown fields, foreign ID, revoked permission, repeated mutation key and unavailable dependency. Assert no protected effect/output on denial. Exact OpenAPI bodies and protocol fixtures must be reviewed before implementation; this page is not a running API.


## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
