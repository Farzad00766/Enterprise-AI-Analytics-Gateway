# Contract Testing

Status: draft engineering specification; no production implementation exists.

## Objective and test design

Run `python scripts/validate_foundation.py --require-jsonschema` after installing the approved validation-only dependency. Check Draft 2020-12 schemas, synthetic fixtures, local references and negative mutations. Later test generated OpenAPI/DTO parity, adapter capability/error contracts, selected MCP SDK negotiation and result/schema invariants. Structural validation is not authorization or protocol certification.

## Fixtures and ownership

The owning context maintains synthetic positive/negative fixtures and explicit expected outcomes. No real credentials or raw enterprise records are allowed. Use unique IDs and reset test environments safely; tests must not commit/push or provision unapproved resources.

## Evidence and gate

Phase 0.1 adds the [hardening structural suite](../../tests/contract/test_hardening_contracts.py) and [portable validation workflow](../../CONTRIBUTING.md). Current [test evidence](../hardening-test-results.json) is separate from historical initialization evidence. The suite deliberately demonstrates that schema-valid SQL text is not proof of SQL safety; no runtime authorization, database isolation or analytics implementation is claimed.

Foundation-tool test command: `python -m unittest discover -s tests/contract -p "test_*.py" -v`. Seven tests cover valid links/fragments, missing/escaping links, local schema pointer errors, prohibition of remote schema fetches and mutation isolation. The executed initialization results are in the [report](../initialization-report.md); these tests do not validate production behavior.

Record environment/dependency versions, executed command, test names, expected/actual result and known skips. Link [requirements traceability](../02-requirements/requirements-traceability.md), [MVP acceptance](../12-mvp/mvp-acceptance-criteria.md) and [open validation issues](../13-development/open-issues-and-validation.md). Behavioral tests are pending product implementation.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
