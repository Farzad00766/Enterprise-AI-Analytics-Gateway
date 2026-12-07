# Scheduler

## Purpose and responsibilities

Separate schedule evaluation process submitting authorized analytical jobs. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: application scheduling/execution ports. Forbidden: business automation or direct source execution. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

src/eaag_scheduler/{host,dispatch,leases}. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

P1; directory documents future process, no runnable scheduler. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/05-subsystems/scheduling.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
