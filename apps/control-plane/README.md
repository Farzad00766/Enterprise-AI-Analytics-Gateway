# Control Plane

## Purpose and responsibilities

Modular management API composition root and background-job host entry points. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: application ports, domain and infrastructure adapters. Forbidden: cross-context table access and inline analytical execution. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

src/eaag_control_plane/{api,modules,adapters}; separate background-worker entrypoint. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

Slice 01 provides only `eaag_control_plane.isolated.compose_isolated`, requiring explicit
`mode="isolated-test"`. Other modes reject; importing starts no server or service.
Production hosting and background jobs remain unimplemented.
See the [implementation report](../../docs/13-development/phase-01-slice-01-report.md).

## Specification and acceptance

Read [the relevant specification](../../docs/03-architecture/control-plane.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
