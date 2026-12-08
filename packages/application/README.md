# Application

## Purpose and responsibilities

Use cases, unit-of-work ports, authorization orchestration and context facades. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: domain and contract ports. Forbidden: framework/ORM/engine/provider imports in pure models; application internals from other contexts. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

src/eaag_application/ with explicit public ports; shared-ui uses src/components and tokens. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

Slice 04.1 `coordination` provides explicit transaction orchestration and minimal owned
eligibility projections. No infrastructure handles enter the ports; candidate PostgreSQL
atomicity/security awaits user-run integration validation. Production stays disabled.

Slice 04 `governance` coordinates explicit Membership/Governance repository ports and
current eligibility/delegation/audit ports; it returns candidate-only permissions, not final
policy Allow. Cross-context administrator disablement/bootstrap coordination is blocked.

Slice 03 adds `eaag_application.identity` ports, isolated local-authentication/session/
bootstrap/recovery orchestration and canonical mappings. Identity success grants no
tenant membership/permission. All production security integration remains blocked.

Slice 01 implements creation orchestration and minimal ports in `src/eaag_application/organizations/`.
`testing/` contains explicitly synthetic, deny-by-default adapters and in-memory rollback
tests only; no production identity, policy, secrets or durable audit implementation.
See the [implementation report](../../docs/13-development/phase-01-slice-01-report.md).

## Specification and acceptance

Read [the relevant specification](../../docs/03-architecture/component-architecture.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
