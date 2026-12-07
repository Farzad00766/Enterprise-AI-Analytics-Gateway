# Phase 0.1 Architecture Hardening report

## 1. Executive technical summary

Targeted hardening preserves the monorepo and accepted product architecture. ADR-036 separation is corrected to Accepted; lifecycle/publication/version/package mechanics remain proposed. No product business logic, API handler, migration, infrastructure service or licensing enforcement is implemented. No commit/push/staging/history change is performed.

## 2. Original and confirmed baseline

The [historical initialization report](../initialization-report.md) and [historical validation results](../validation-results.json) remain unchanged. The actual pre-change run passed seven unittest cases, fifteen schemas, twenty positive examples and 151 negative structural mutations with no foundation errors; [baseline evidence](../hardening-baseline.json) distinguishes historical and confirmed current baseline. Original validator report writes were redirected during audit only to preserve history.

## 3. Confirmed findings and already resolved findings

See [audit inventory](architecture-hardening-audit.md). Confirmed: ADR-036 status mismatch, missing Phase 1 runtime/API contracts, weak policy/metric shapes, missing SQL contract, rigid fifteen-schema validator and incomplete per-issue readiness detail. Already present: 59 unique ADRs, all 25 subsystem sections, domain repository/event inventory, pipeline node matrix, fourteen query stages, analytics-only/AI-optional boundaries and correct P1/P2 scope separation. Existing solutions were refined, not regenerated.

## 4. ADR corrections

[Reconciliation report](adr-reconciliation.md) documents previous/current status, reason and open refinements. Only ADR-036 changes architectural status. ADR-037/038/041/045 remain Proposed; all original IDs and other statuses are preserved. Historical reports intentionally retain the older status as historical evidence.

## 5. Domain, identity and tenant improvements

[Platform contracts](../06-contracts/platform-foundation.md) specify organization/workspace invariants, memberships, roles/principals, explicit platform/tenant ownership, sharing, application services, ports/events and transactions. [TenantContext](../06-contracts/tenant-context.md) separates verified identity, selected scope, current authorization, delegated requester and workload identity across HTTP/MCP/jobs/query/pipeline/scheduler/AI/extensions/events. Suspension/delete/movement details remain proposed where unapproved.

## 6. Policy, secrets and audit

[Policy](../06-contracts/policy-dsl.md) defines PAP/PIP/PDP/PEP, trusted attributes, five outcomes, restrictive combination, typed AST/obligations and enforcement ownership/inference/cache concerns. [Secrets](../06-contracts/secret-management.md) defines provider-neutral references, scoped broker handles, expiry/rotation/revocation/audit/outage behavior. [Audit](../06-contracts/audit-event.md) defines security events and mandatory durable intent, failure/saturation/spool/integrity/retention/recovery behavior. VAL-006/013/016/017 remain runtime/security blockers; schemas cannot close them.

## 7. Semantic and Metrics Engine refinements

Existing DSL/subsystem files now address product logical types, proposed driver/engine mappings, grain/keys/cardinality/join paths/fan-out, pinned composition and invalidation. Typed metric AST supports calculated/ratio/conditional/dependency semantics; eight banking definitions include expected hand-defined oracle values and edge/authorization discussion. Advanced time operations are explicitly gated and not promoted to P0. No analytical engine executed these examples.

## 8. Query and Execution refinements

Dedicated direct-SQL/parameter/context/validation shapes preserve the same policy/planning/output path as semantic queries. SQL AST/dialect/read-only/side-effect rejection and unenforceable obligation denial are explicit. PostgreSQL owns job state; at-least-once queue notifications, fenced leases, cancellation/retry races and governed result/fallback are specified. [Secure plane communication](../08-security/plane-communication.md) preserves separate requester/workload identities without a premature service mesh.

## 9. Schemas, examples and OpenAPI

[Schema inventory](../06-contracts/schema-inventory.md) and [machine inventory](../../schemas/inventory.json) cover original and new contracts with owner/phase/spec/ADR/example references. Phase 1 reusable fragments avoid a separate schema file per value object. Dataset/BI/Monitor/Dashboard receive boundary schemas only, not full feature implementation. [Canonical OpenAPI](../../packages/contracts/openapi/platform-foundation.yaml) specifies management identity, organizations/workspaces/memberships, roles/permissions/assignments, policies/preview, service accounts, secret-reference metadata/rotation/revocation and audit reads. Internal tenant/PDP/secret resolution models are not public authority. Markdown/schema/OpenAPI responsibilities are explicit.

## 10. Technology validation

Authoritative PyPI/npm metadata was retrieved for 29 candidate version snapshots, including runtime/dependency/peer/license metadata and available artifact integrity. [Evidence](../10-infrastructure/technology-evidence.json) is registry fact, not installed product compatibility, full license review, vulnerability clearance or legal approval. Other distributions/providers remain unverified. No product dependency was installed. An isolated development-only validator venv was created; the original referencing 0.37.0 pin conflicted with jsonschema-path's <0.37.0 constraint, and referencing 0.36.2 resolved installation. Full product compatibility/license/offline matrices remain open. Nineteen [PoC plans](../10-infrastructure/technical-validation-plan.md) have not been executed.

## 11. MVP reconciliation and development dependencies

No confirmed priority contradiction required scope expansion. [Priority baseline](../12-mvp/priority-baseline.json) preserves BI/import-export/dashboard/scheduling/basic forecasting/materialization/intelligent suggestions/lineage at P1, advanced/marketplace/distributed capabilities at P2. [Phase 1 specification](phase-01-platform-foundation.md), [persistence](phase-01-persistence.md) and [18-task dependency backlog](phase-01-backlog.md) exclude production analytical/MCP/AI/BI functionality. Security effect gates are distinct from pure-domain implementation readiness.

## 12. Validation results

Current executed results belong to [hardening evidence](../hardening-validation-results.json) and [test evidence](../hardening-test-results.json), not the historical file. The final structural suite passed with no errors or warnings:

| Check | Executed result |
|---|---|
| Unittest suite | 41 passed: 7 preserved tests and 34 new structural tests |
| Schema/meta/reference validation | 25 draft schema files; 59 inventoried contract targets |
| Mapped examples | 108 fixtures: 89 valid and 19 deliberately invalid |
| Negative structural checks | 585 rejected malformed fixtures/mutations |
| OpenAPI | One canonical YAML, 41 operations and 353 request/response examples validated |
| ADR and requirement checks | 59 ADRs and 295 unique requirement/acceptance definitions |
| Validation-register/priority coverage | All 19 original issues and 11 preserved priority assertions checked |
| Relative links | No broken links/fragments; exact evolving count in current evidence |
| Development dependency consistency | `pip check` returned exit 0, no broken requirements |

Actual portable commands:

```powershell
.\.venv-validation\Scripts\python.exe -m pip check
.\.venv-validation\Scripts\python.exe -m unittest discover -s tests/contract -p "test_*.py" -v
.\.venv-validation\Scripts\python.exe scripts/validate_foundation.py --require-jsonschema --require-openapi
```

Environment: Python 3.12.10, Windows AMD64, exact development-only dependencies in `tooling/requirements-validation.txt`. No product dependencies were installed. Earlier checks caught malformed generic OpenAPI examples (cursor consistency, policy paths and service-account shape), which were replaced with mapped synthetic fixtures. A validation run timed out because the reference checker reparsed the full YAML for every local pointer; per-run caching fixed that tooling defect and has a regression test. These failures and the dependency-resolution conflict are real findings, not omitted evidence or product benchmarks.

Structural checks are not runtime authorization, SQL safety, sandbox, deployment/recovery or benchmark evidence. No Mermaid renderer was installed/available in the validation environment; Mermaid source was reviewed, but rendered/syntax-tool validation remains explicitly unverified rather than passed.

## 13. Nineteen validation issues, risks and blockers

[Complete coverage](technical-validation-coverage.md) and [machine dispositions](validation-coverage.json) preserve every VAL-001..019 owner, original evidence and gate, with severity/phase/ADRs/specifications/decisions/tests/available/missing evidence/dependencies/actions. No issue is Resolved by this task. Critical policy/secret/bootstrap/audit validation remains outstanding; product licenses, dependency matrix, database/engine/MCP/BI/plugin/secure dispatch, performance/SLO/offline/recovery evidence is still required at its own gate. VAL-018 commercial entitlement remains an unapproved product/legal option and never a mandatory activation subsystem.

**Blocking for protected Phase 1 effects:** VAL-006/013/016/017; VAL-001/002 before production dependency approval. **Non-blocking for isolated Phase 1 domain work:** future MCP/BI/federation/plugin protocols, distributed processing, advanced analytical time behavior and P1 package import/export. VAL-015 blocks only the specific unresolved storage/publication mechanics being implemented, not all domain modeling.

## 14. Separate readiness assessments

See [readiness gates](readiness-gates.md). Engineering Foundation is reviewable; Hardening completion is conditioned on the recorded structural suite. Isolated Phase 1 domain work is conditionally ready for explicit review/authorization; security adapter/spike implementation can proceed under disabled effect gates, not production-approved selection. **Protected runtime enablement remains Blocked by VAL-006/013/016/017. Production deployment remains Blocked.** Future analytical phases are not evaluated and do not unnecessarily block isolated domain work.

## 15. Preservation, change inventory and first implementation task

The [change inventory](../hardening-changes.json) records actual created/modified paths and preserved historical/image hashes. No old files are removed. Original initializer scripts are not rerun or used as ongoing document generators.

Actual change summary: **135 files created, 69 existing files modified, zero files deleted**. New files are contracts, synthetic examples, canonical OpenAPI, validation/regression tooling and missing phase/readiness/security specifications—not runnable application services. Ten new schema files extend the original fifteen; four original analytical/policy schema files are refined. The original seven validator tests remain unchanged, with 34 additional structural test cases in one new test module. ADR-036 is the only individual ADR changed; ADR navigation and validation expectations are aligned. Exact file lists and before/after hashes for modified existing files are in the change inventory.

Recommended next task: review Phase 0.1 artifacts, then explicitly authorize P1-001/P1-002 and a pure organization/workspace value-object/invariant test slice with fail-closed fake identity/policy/secret/audit ports. Do not start production implementation automatically, process real credentials or enable protected APIs before the corresponding evidence gates.
