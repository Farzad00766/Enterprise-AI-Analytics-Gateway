# Database

## Purpose and responsibilities

Infrastructure design and future deployment adapters. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: approved pinned infrastructure after PoCs. Forbidden: production defaults or public exposed services without review. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

reviewed templates, health probes, policy and recovery tests. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

Slice 02 includes an opt-in disposable PostgreSQL Compose environment, candidate Alembic
migration and SQLAlchemy adapters. Database tests are pending user execution; no database
was provisioned by the agent. Kubernetes/production deployment remain unimplemented.
See [setup and threat model](testing/README.md).

## Specification and acceptance

Read [the relevant specification](../../docs/10-infrastructure/deployment-strategy.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
