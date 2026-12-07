# Contract

## Purpose and responsibilities

Maintain schema fixtures, public adapter/error/result contracts and future OpenAPI/MCP compatibility tests. `test_foundation_validator.py` tests the validation tooling itself using only the standard library. Run `python -m unittest discover -s tests/contract -p "test_*.py"`; this is not a production behavior suite.

Executable acceptance evidence at the named test layer. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: test fixtures, public contracts and layer-specific adapters. Forbidden: live customer data and unapproved production access. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

positive and denial cases linked to stable requirement IDs. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

Only foundation validation exists; behavioral tests pending implementation. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/11-testing/testing-strategy.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
