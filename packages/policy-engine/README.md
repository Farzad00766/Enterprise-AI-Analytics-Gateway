# Policy Engine

## Purpose and responsibilities

Central decision port, obligations and policy combining rules. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: identity/resource attribute contracts. Forbidden: framework/ORM/engine/provider imports in pure models; application internals from other contexts. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

src/eaag_policy_engine/ with explicit public ports; shared-ui uses src/components and tokens. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

Slice05.2 supplies standard-library reference adapters under src/eaag_policy_engine for
the existing development distribution, not a standalone service. Pure values live in
eaag_domain.policy; application ports/orchestration in eaag_application.policy. No external
engine, production policy administration or protected runtime is activated. See the
[isolated design](../../docs/13-development/slice-05-2-policy-foundation.md) and
[implementation report](../../docs/13-development/phase-01-slice-05-2-report.md).

## Specification and acceptance

Read [the relevant specification](../../docs/05-subsystems/policy-engine.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
