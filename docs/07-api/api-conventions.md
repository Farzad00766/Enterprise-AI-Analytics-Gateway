# API Conventions

Status: draft engineering specification; no production implementation exists.

## Status and routing

These are draft REST interface specifications, not implemented endpoints or generated OpenAPI. `/api/v1` is the proposed transport namespace; resource schemas remain `v1alpha1`. All routes require verified identity except explicitly approved authentication initiation/health endpoints. Resolve tenant scope from trusted membership and authoritative resource ownership, not path/body values alone.

## Request and response rules

JSON request bodies use versioned contracts. Return 201 for created definitions, 200 for synchronous views/results, 202 plus execution/status link for accepted jobs and 204 for completed deletion where applicable. Mutations use optimistic version/If-Match and return 409 on conflict. Execution/export/import submission uses tenant+subject-bound idempotency keys and request digests; mismatched reuse conflicts.

Lists use filtered opaque cursors; non-disclosing 404 may replace 403. Standard error fields are code/message/correlationId/retryable and safe details. Add request size/rate limits and audit correlation. Authorization is enforced again at dispatch and output delivery. OpenAPI generation and exact payload/operation IDs are implementation gates, not compatibility claims.

See [errors](../06-contracts/error-contract.md), [pagination](../06-contracts/pagination-contract.md) and [versioning](../06-contracts/versioning-contract.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Canonical Phase 1 transport contract

The [OpenAPI draft](../../packages/contracts/openapi/platform-foundation.yaml) owns exact operation IDs, request/response shapes, authentication, scope/authorization, audit, pagination/filtering, correlation, idempotency, concurrency and operation-specific errors. JSON Schema owns shared data shapes; this page owns semantic rationale only. Future handlers/models must generate from or parity-test against those artifacts. Internal PDP/TenantContext/secret-resolution DTOs are not public client authority. Secret metadata management never returns values. Public policy preview accepts a server-owned synthetic fixture ID, not arbitrary subjects/roles.
