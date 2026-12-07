# Phase 1 — Platform Foundation implementation specification

Status: implementation contract ready for review; no production implementation authorized by Phase 0.1.

## Objectives and approved scope

Implement organization/workspace identity and memberships; local/provider-independent identity and optional OIDC adapter; role/permission/resource grants; verified TenantContext; product-owned policy abstraction; ownership/sharing; provider-independent secret references/broker; durable security audit; scoped management REST and basic management UI. Preserve independently operable on-premise deployment and no mandatory LLM/Oracle AI/activation dependency.

Required contexts: Organization Management, Identity Management, Data Governance (authorization/policy/sharing), Secret Management and Audit Management. Deployment/Observability provide composition and sanitized operational ports, not unrestricted business data authority. [Platform contracts](../06-contracts/platform-foundation.md), [tenant propagation](../06-contracts/tenant-context.md), [policy DSL](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md) and [audit](../06-contracts/audit-event.md) are normative drafts.

## Explicit exclusions

No production Semantic/Metrics/Pipeline Engine, MCP Gateway, Assistant, Advanced Analytics, BI Gateway, Marketplace or operational automation. Their contracts inform boundaries but do not enter Phase 1 runtime. No source connections, raw business data or real enterprise credentials before corresponding runtime gates. No production migrations during hardening. Import/export remains P1, not a Phase 1 prerequisite.

## API and infrastructure

[Canonical OpenAPI](../../packages/contracts/openapi/platform-foundation.yaml) owns transport operations; reusable JSON Schema owns data shapes; Markdown owns semantic/security invariants. No handlers exist. API models must be generated or parity-tested against canonical contracts, not separately invented. Internal PDP/TenantContext/SecretResolutionResult are not arbitrary client request bodies.

Dedicated PostgreSQL is operational authority. FastAPI/Pydantic/SQLAlchemy/Alembic and React/Vite are candidates pending the [technology matrix](../10-infrastructure/technology-evaluation.md). RabbitMQ/Celery/Valkey/object storage are not prerequisites for a pure foundation slice; PostgreSQL transactional audit intent/outbox and fake adapters can test domain contracts. No cache or broker as sole authoritative state.

## Implementation sequence

Review contracts/ADR-036 → isolated domain/tooling → composition and ports → persistence/RLS PoCs → organization/workspace/identity → memberships/roles and validated context → policy decision/enforcement → secret/audit providers → REST/UI → security/acceptance evidence. Audit and fail-closed fake ports must exist before any protected adapter is enabled. The detailed [backlog](phase-01-backlog.md) distinguishes specification/code readiness from enabling effects.

## Persistence and security requirements

Follow [persistence specification](phase-01-persistence.md). Immutable organization/workspace ownership; explicit platform records; optimistic versions; scoped foreign-key consistency; transactional audit intent; application authorization plus non-bypass RLS roles. Password/token/secret cryptography delegates to reviewed libraries/providers. Never auto-grant roles from IdP claims, trust caller tenant headers, bypass the PDP, log raw credentials or use visibility as permission.

## Acceptance criteria and required tests

- **AC-PHASEONE-001:** Create two organizations/workspaces/memberships using authorized principals; all foreign-ID/list/cursor/role assignment attempts deny with no protected data/effect.
- **AC-PHASEONE-002:** Concurrent mutations enforce expected versions and idempotency digest; one successful change has durable audit intent and no conflicting update escapes.
- **AC-PHASEONE-003:** Local bootstrap/login/session/recovery and selected OIDC mapping pass their adversarial tests before enablement; no default/permanent bootstrap credential exists.
- **AC-PHASEONE-004:** Every protected REST/application/repository path uses verified context and current policy; indeterminate/outage/unsupported obligations deny.
- **AC-PHASEONE-005:** Synthetic secret rotation/revocation/provider outage and audit outage/recovery tests pass before real material is admitted.
- **AC-PHASEONE-006:** Management UI sends no credentials/internal authorization contexts, clears tenant state and cannot bypass server denial. Platform operates with no LLM/Oracle AI.

Use domain unit, schema/OpenAPI parity, PostgreSQL transaction/RLS/pool, authentication/role/self-escalation, policy revocation, secret canary and audit crash/outage tests. Documentation validation is not behavioral acceptance. See [traceability](../02-requirements/requirements-traceability.md).

## Blocking decisions and readiness

VAL-001/002 block production dependency approval. VAL-006 blocks policy-protected effects; VAL-013 real credentials; VAL-016 platform authentication/bootstrap enablement; VAL-017 protected effects without durable audit guarantees. VAL-015 only blocks specific unresolved publication/storage mechanics, not all Phase 1 modeling or P1 package export/import. VAL-004/003/007/008 do not unnecessarily block isolated domain work. Gate A remains **Blocked for full protected runtime**, with isolated domain implementation conditionally ready after explicit review. See [readiness assessment](readiness-gates.md).
