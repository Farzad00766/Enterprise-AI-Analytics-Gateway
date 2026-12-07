# Error Contract

Status: draft engineering specification; no production implementation exists.

## Stable sanitized error

JSON object: `code` (stable machine identifier), `message` (safe explanation), `correlationId`, optional `details` (allowlisted field errors) and `retryable` boolean. Proposed codes: INVALID_ARGUMENT, UNAUTHENTICATED, NOT_FOUND, FORBIDDEN, CONFLICT, POLICY_UNAVAILABLE, UNSUPPORTED_CAPABILITY, LIMIT_EXCEEDED, DEADLINE_EXCEEDED, CANCELLED and INTERNAL_ERROR.

REST mapping: 400/422 validation, 401 authentication, non-disclosing 404 or 403 authorization, 409 optimistic/idempotency conflict, 429 admission limits, 503 unavailable dependency; asynchronous execution errors are in job status. Never return raw SQL/parameters, driver stack, credentials or hidden resource names. MCP maps to selected protocol errors after compatibility validation.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
