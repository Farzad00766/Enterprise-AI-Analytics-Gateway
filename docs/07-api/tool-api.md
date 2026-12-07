# Tool API

Status: draft engineering specification; no production implementation exists.

## Ownership and routes

Owner: AI Tool Management. Proposed operations: `POST /api/v1/workspaces/{workspaceId}/tools; POST /api/v1/tools/{id}/publications; POST /api/v1/tools/{id}/invocations`.

## Payload and result

AnalyticalTool envelope or typed inputs → publication or execution. Validate against the [contract catalogue](../06-contracts/contract-conventions.md) and resource-specific schemas before application validation. List/read response DTOs must omit secret references where even their identifiers are restricted.

## Authorization and invariants

Publishing never grants source rights; discovery and execution intersect current caller policy with tool restrictions. Tenant/workspace and referenced-revision checks precede effects. Return filtered results; never rely on route visibility as enforcement.

## Error, concurrency and audit behavior

Use [API conventions](api-conventions.md). Invalid shape/reference yields sanitized validation/not-found errors, stale edit versions yield conflict, unavailable policy fails closed. Record actor, scope, action, resource/revision, decision, outcome and correlation. Do not expose hidden resource names or underlying driver messages.

## Contract acceptance

For each operation test valid scoped input, malformed/unknown fields, foreign ID, revoked permission, repeated mutation key and unavailable dependency. Assert no protected effect/output on denial. Exact OpenAPI bodies and protocol fixtures must be reviewed before implementation; this page is not a running API.


## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
