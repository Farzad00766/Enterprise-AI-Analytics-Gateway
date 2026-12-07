# Fixtures

## Purpose and responsibilities

Store deterministic synthetic identity/membership, source schema/data, query, result, tool and policy fixtures. Include expected denied outcomes and revision references. Never copy customer data, real tokens or usable credentials; synthetic canaries must be unmistakable and restricted to tests.

Executable acceptance evidence at the named test layer. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: test fixtures, public contracts and layer-specific adapters. Forbidden: live customer data and unapproved production access. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

positive and denial cases linked to stable requirement IDs. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

Only foundation validation exists; behavioral tests pending implementation. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/11-testing/testing-strategy.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
