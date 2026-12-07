# Phase 0.1 audit findings

Status: verified repository audit; implementation is not authorized by this report.

## Baseline and preservation

The initial tree has 402 foundation files and 80 user images, no product source, no commits and no staged changes. Root and all three scoped AGENTS.md files were inspected. The documentation index, initialization report, manifest, historical validation output, all 59 ADR directions, domain/architecture/MVP roadmap, all fifteen schemas, examples and validator/tests were inspected. Existing user files are the baseline, not disposable generated output. No initializer will be rerun.

The original `docs/initialization-report.md` and `docs/validation-results.json` are historical evidence and remain byte-for-byte unchanged. The existing validator normally overwrites the latter; the audit executed its original entrypoint with only the report write redirected outside the repository. This preserved the check implementation and historical results. The first wrapper attempt failed at shell quoting before running checks; the corrected wrapper returned exit 0. Seven existing unittest cases returned exit 0. See [baseline evidence](../hardening-baseline.json).

## Confirmed findings

| ID | Severity | Dependency | Verified finding | Required correction |
|---|---|---|---|---|
| HARD-001 | High | Phase 1 model contracts | ADR-036 is Proposed despite accepted separation direction; validator hardcodes that mismatch | Accept direction, preserve unresolved mechanics and align index/checks |
| HARD-002 | High | Phase 1 | No machine-readable organization/workspace/principal/tenant/secret/audit/decision contracts | Add strict reusable definitions and positive/negative fixtures |
| HARD-003 | High | Protected runtime | Policy conditions only eq/ne and untyped obligation values; no PDP request/response | Define typed expressions, obligations and PAP/PIP/PDP/PEP boundaries; VAL-006 remains open |
| HARD-004 | High | Phase 1 API | API pages have routes but no OpenAPI artifacts | Add canonical OpenAPI 3.1 contract under packages/contracts with schema references |
| HARD-005 | Medium | Phase 3 | Metrics support only sum/count/avg/min/max; no typed calculated expression tree | Extend draft metric contract and grain/time semantics without implementing engine |
| HARD-006 | High | Phase 4 | No dedicated SQL request/context/validation schemas | Add contract and explicit rejection/enforcement rules |
| HARD-007 | Medium | Validation | Validator requires exactly fifteen schemas; no inventories, negative-file mapping, OpenAPI or YAML checks | Preserve old coverage and add inventory-based coverage, strict references and regression tests |
| HARD-008 | High | Runtime/production gates | VAL-001..019 are intact but lack per-issue severity, phase, evidence and readiness distinctions | Preserve original rows; add individual dispositions and comprehensive coverage report |
| HARD-009 | Medium | Developer workflow | Baseline full-schema command relies on a temporary dependency path; broad development version range | Provide pinned isolated validation environment; preserve historical command records |

## Findings already resolved in the baseline

- All 59 ADR identifiers and related file references exist; no renumbering is required.
- All 35 subsystem specifications already have the required 25 sections; retain this format.
- Explicit domain repository/event inventory, pipeline node matrix and fourteen-stage query flow already exist; refine rather than recreate them.
- No LLM/Oracle AI dependency, analytics-only source writes prohibition, engine neutrality and isolated execution are already specified.
- BI, dashboard builder, import/export, scheduling, forecasting, intelligent suggestions, materialization and lineage visualization remain P1; marketplace/distributed capabilities remain P2. No confirmed priority conflict requires P0 expansion.
- Mandatory uniform lifecycle/human approval are already rejected. Direct publishing remains authorized and structurally/security validated.
- VAL-006/013/016/017 already block protected effects/credentials/bootstrap/audit enablement; documentation must not close those gates.

## Change plan

1. Reconcile ADR-036 and retain all other statuses and identifiers.
2. Harden existing domain/subsystem/security pages; add only missing normative contracts and Phase 1 persistence/readiness artifacts.
3. Add reusable schemas, deterministic fixtures and canonical OpenAPI without handlers.
4. Refine later analytical semantics as phase-gated drafts, not Phase 1 dependencies.
5. Reconcile every existing validation issue, specify PoCs and technology evidence requirements.
6. Extend existing validation, run structural/regression suites, assess domain/security/runtime/production readiness separately.

No commit, push, staging, branch/history modification, production dependency installation or product business implementation is part of this phase.
