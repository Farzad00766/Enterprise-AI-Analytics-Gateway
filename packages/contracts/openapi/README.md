# Platform Foundation OpenAPI authority

`platform-foundation.yaml` is the canonical OpenAPI 3.1 entry document for Phase 1. One document avoids competing service specifications while the management core remains a modular monolith. It reuses relative Draft 2020-12 JSON Schema references under `schemas/`; definitions there own structural shapes. Markdown owns domain/security invariants and phase priority. Future FastAPI/Pydantic models must be generated from or parity-tested against these contracts, never treated as an independent authority.

No handlers, credentials, actual issuer or deployment server are configured. Bearer authentication is a provider-independent boundary, not a selected token/session implementation. Every operation documents scope/action/audit/validation and relevant sanitized error responses; hidden resources return non-disclosing 404. Policy preview uses server-owned synthetic fixtures, not a public arbitrary-identity PDP API. Ordinary secret-reference APIs contain no value field.

Run the [portable validation workflow](../../../CONTRIBUTING.md). OpenAPI structural/example validity does not prove auth, membership consistency, optimistic concurrency, idempotency, mandatory audit or secret safety at runtime. See [Phase 1 specification](../../../docs/13-development/phase-01-platform-foundation.md).
