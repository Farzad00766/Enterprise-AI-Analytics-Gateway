# Domain

## Purpose and responsibilities

Pure bounded-context aggregates, value objects, domain services and events. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: standard-library and reviewed value contracts only. Forbidden: framework/ORM/engine/provider imports in pure models; application internals from other contexts. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

src/eaag_domain/ with explicit public ports; shared-ui uses src/components and tokens. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

Slice 04 adds independently versioned `organizations.membership` and Governance public
scope/permission/role/assignment models. No implicit inheritance, invented role lifecycle
or domain dependency on authentication/persistence frameworks.

Slice 03 adds pure Identity principal/provider references, authentication context,
internal credential/session values and repository/service-identity boundaries in
`eaag_domain.identity`; it imports no authentication or persistence library.

Slice 01 implements pure Organization/Workspace values, aggregates, events and repository
ports under `src/eaag_domain/organizations/`. Standard-library only; no persistence or
authorization implementation. Trusted external facts do not authenticate themselves.
See the [implementation report](../../docs/13-development/phase-01-slice-01-report.md).

## Specification and acceptance

Read [the relevant specification](../../docs/04-domain/domain-model.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
