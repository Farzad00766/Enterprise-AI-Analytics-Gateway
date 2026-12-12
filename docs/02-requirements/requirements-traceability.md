# Requirements Traceability

FR-AUDITINTENT-001 / SEC-AUDIT-001 / SEC-TENANT-001 / FR-SECRET-001: [Slice07.2 report](../13-development/phase-01-slice-07-2-report.md)
and [owner decisions](../13-development/slice-07-2-owner-decisions.md) map the versioned v1alpha2
dual-actor representation, authoritative Workspace scope, integrity-aware protected admission and
fail-safe revocation to source, tests and remaining durable-validation gaps. Candidate `s072_001`
is authored, not executed. P1-011/P1-012 Partial; VAL-013/017 Open; production Disabled.

The [Slice 07 matrix](../13-development/slice-07-secret-decisions.md#requirements-traceability)
records isolated FR-SECRET-001, AC-SECRET-001, FR-CONTEXT-001 and FR-AUDITINTENT-001 coverage
and traces remaining validation to VAL-013 and the owning context.

FR-AUDITINTENT-001 / SEC-AUDIT-001 / SEC-TENANT-001: [Slice06.3 report](../13-development/phase-01-slice-06-3-report.md)
and [decision reconciliation](../slice-06-3-lease-decision-reconciliation.json) map the
post-lock lease correction and scoped negative cases. New incremental s063_001 preserves
applied bytes; 19 lease PostgreSQL methods are authored, not executed. AUD-INTEGRITY-002
is a separate persisted-corruption recovery blocker. P1-011 Partial, VAL-017 Open,
production authorization/audit/protected runtime disabled.

FR-AUDITINTENT-001 / SEC-AUDIT-001: [Slice06 final evidence/security closeout](../13-development/phase-01-slice-06-final-validation-report.md)
maps actual user624/624 combined tests to the supported isolated audit subset. The
[assertion review](../slice-06-closeout-assertion-review.json) distinguishes direct database
assertions from synthetic/untested claims. AUD-LEASE-001 blocks unconditional isolated
acceptance; [lease analysis](../slice-06-closeout-lease-fencing-review.json) requires Slice06.3
and a new migration after applied s06_001. P1-011 Partial, VAL-017 Open, production disabled.

FR-AUDITINTENT-001 and partial AC-AUDITINTENT-001: [Slice06 report](../13-development/phase-01-slice-06-report.md)
and [VAL-017 matrix](../slice-06-val017-matrix.json) map the isolated durable-intent/outbox/tamper
subset to offline tests and authored (unexecuted) PostgreSQL tests. This does not complete durable
delivery, crash durability or retention acceptance; P1-011 remains Partial.

Slice05.2/05.2.1 [final validation](../13-development/phase-01-slice-05-2-final-validation-report.md)
maps the isolated policy subset to successful actual user validation (509 combined tests) and the
[closeout assertion review](../slice-05-2-closeout-integration-assertion-review.json). This is not
full AC-PDP-001 job/runtime/delivery/row/column/AI/BI acceptance or production audit; P1-010 and
FR-PDP-001 production completion remain open. The two real-resolver integration tests verify the
isolated boundary; one diagnostic-marker limitation is documented, not a security gap.

FR-PDP-001, FR-POLICY-001..003 and partial AC-POLICY-001..003 / SEC-POLICY-001 /
SEC-TENANT-001: [Slice05.2 report](../13-development/phase-01-slice-05-2-report.md) and
[semantic acceptance](../slice-05-2-semantic-acceptance.json) map the implemented isolated
policy subset to actual offline tests. This is not full AC-PDP-001 job/runtime/delivery/row/
column/AI/BI acceptance, production audit or full P1-010 completion. Unknown/indeterminate/
unsupported paths prevent the synthetic effect; general policy semantics remain Proposed.

FR-CONTEXT-001 and partial AC-CONTEXT-001/002: [Slice05.1 final review](../13-development/phase-01-slice-05-1-final-validation-report.md)
maps actual user378/378 evidence to isolated local human organization/workspace resolution,
exact eligibility/revalidation and owning-organization continuity. All previous283/342/355 IDs
are retained. Canonical TenantContext is unchanged. No final authorization, job/delivery
enforcement, resource authorization, production delegation, durable denial audit, production
acceptance or full P1-009 completion is asserted. AC-FOUNDATION-002 receives additional scoped
membership-version/audit-rollback/continuity evidence, not closure of its full production gate.

Status: draft engineering specification; no production implementation exists.

## P0 traceability

| Requirement family | Owner specification | Acceptance evidence |
|---|---|---|
| FR-IDENT-001..003 | [Identity Management](../05-subsystems/identity-management.md) | AC-IDENT-001..003; execute only in its declared priority |
| FR-ORG-001..003 | [Organization Management](../05-subsystems/organization-management.md) | AC-ORG-001..003; execute only in its declared priority |
| FR-WORK-001..003 | [Workspace Management](../05-subsystems/workspace-management.md) | AC-WORK-001..003; execute only in its declared priority |
| FR-CONN-001..003 | [Connector Framework](../05-subsystems/connector-framework.md) | AC-CONN-001..003; execute only in its declared priority |
| FR-DISC-001..003 | [Intelligent Discovery](../05-subsystems/intelligent-discovery.md) | AC-DISC-001..003; execute only in its declared priority |
| FR-CAT-001..003 | [Data Catalog](../05-subsystems/data-catalog.md) | AC-CAT-001..003; execute only in its declared priority |
| FR-SEM-001..003 | [Semantic Engine](../05-subsystems/semantic-engine.md) | AC-SEM-001..003; execute only in its declared priority |
| FR-METRIC-001..003 | [Metrics Engine](../05-subsystems/metrics-engine.md) | AC-METRIC-001..003; execute only in its declared priority |
| FR-QUERY-001..003 | [Query Engine](../05-subsystems/query-engine.md) | AC-QUERY-001..003; execute only in its declared priority |
| FR-QWB-001..003 | [Query Workbench](../05-subsystems/query-workbench.md) | AC-QWB-001..003; execute only in its declared priority |
| FR-ANALYTICS-001..003 | [Analytics Engine](../05-subsystems/analytics-engine.md) | AC-ANALYTICS-001..003; execute only in its declared priority |
| FR-PIPELINE-001..003 | [Pipeline Engine](../05-subsystems/pipeline-engine.md) | AC-PIPELINE-001..003; execute only in its declared priority |
| FR-PSTUDIO-001..003 | [Analytics Pipeline Studio](../05-subsystems/analytics-pipeline-studio.md) | AC-PSTUDIO-001..003; execute only in its declared priority |
| FR-EXEC-001..003 | [Execution Runtime](../05-subsystems/execution-runtime.md) | AC-EXEC-001..003; execute only in its declared priority |
| FR-RESULT-001..003 | [Result Management](../05-subsystems/result-management.md) | AC-RESULT-001..003; execute only in its declared priority |
| FR-TRUST-001..003 | [Analytical Trust Framework](../05-subsystems/analytical-trust-framework.md) | AC-TRUST-001..003; execute only in its declared priority |
| FR-MCP-001..003 | [MCP Gateway](../05-subsystems/mcp-gateway.md) | AC-MCP-001..003; execute only in its declared priority |
| FR-REG-001..003 | [Dynamic Tool Registry](../05-subsystems/dynamic-tool-registry.md) | AC-REG-001..003; execute only in its declared priority |
| FR-TOOL-001..003 | [AI Tool Management](../05-subsystems/ai-tool-management.md) | AC-TOOL-001..003; execute only in its declared priority |
| FR-BI-001..003 | [BI Access Gateway](../05-subsystems/bi-access-gateway.md) | AC-BI-001..003; execute only in its declared priority |
| FR-BICONN-001..003 | [BI Connector Framework](../05-subsystems/bi-connector-framework.md) | AC-BICONN-001..003; execute only in its declared priority |
| FR-ASSIST-001..003 | [Analytics Assistant](../05-subsystems/analytics-assistant.md) | AC-ASSIST-001..003; execute only in its declared priority |
| FR-LLM-001..003 | [LLM Provider Framework](../05-subsystems/llm-provider-framework.md) | AC-LLM-001..003; execute only in its declared priority |
| FR-UX-001..003 | [Analytics Workspace](../05-subsystems/analytics-workspace.md) | AC-UX-001..003; execute only in its declared priority |
| FR-MON-001..003 | [Monitoring Engine](../05-subsystems/monitoring-engine.md) | AC-MON-001..003; execute only in its declared priority |
| FR-SCHED-001..003 | [Scheduling](../05-subsystems/scheduling.md) | AC-SCHED-001..003; execute only in its declared priority |
| FR-EVENT-001..003 | [Analytical Events](../05-subsystems/analytical-events.md) | AC-EVENT-001..003; execute only in its declared priority |
| FR-POLICY-001..003 | [Policy Engine](../05-subsystems/policy-engine.md) | AC-POLICY-001..003; execute only in its declared priority |
| FR-PDESIGN-001..003 | [Visual Policy Designer](../05-subsystems/visual-policy-designer.md) | AC-PDESIGN-001..003; execute only in its declared priority |
| FR-EXT-001..003 | [Extension Framework](../05-subsystems/extension-framework.md) | AC-EXT-001..003; execute only in its declared priority |
| FR-MARKET-001..003 | [Private Marketplace](../05-subsystems/private-marketplace.md) | AC-MARKET-001..003; execute only in its declared priority |
| FR-PACK-001..003 | [Industry Packs](../05-subsystems/industry-packs.md) | AC-PACK-001..003; execute only in its declared priority |
| FR-CONFIG-001..003 | [Configuration Engine](../05-subsystems/configuration-engine.md) | AC-CONFIG-001..003; execute only in its declared priority |
| FR-DEPLOY-001..003 | [Deployment Management](../05-subsystems/deployment-management.md) | AC-DEPLOY-001..003; execute only in its declared priority |
| FR-AUDIT-001..003 | [Audit And Observability](../05-subsystems/audit-and-observability.md) | AC-AUDIT-001..003; execute only in its declared priority |

NFR-SEC-001, NFR-ISO-001 and SEC-* map to the negative acceptance suite in [MVP acceptance](../12-mvp/mvp-acceptance-criteria.md). NFR-PORT-001 maps to the disconnected LLM/Oracle AI scenarios. NFR-TRACE-001 and GOV-003 map to result/provenance checks. DEP-* and NFR-OPS-001 map to the [release checklist](../12-mvp/mvp-release-checklist.md). GOV-001/002/004/005 map to permission, sharing and publishing tests. NFR-RES-001 maps to cancellation/quota cases in [performance testing](../11-testing/performance-testing.md).

## Evidence state

All behavioral evidence is pending implementation. Foundation validation demonstrates only documentation structure, references and draft schema fixtures. A future test registry must map individual test names/results to these stable IDs; no result is inferred from this matrix.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

Phase 0.1 adds FR-FOUNDATION-001..003 / AC-FOUNDATION-001..003 in [platform contracts](../06-contracts/platform-foundation.md); FR-CONTEXT-001 and AC-CONTEXT-001..002 in [TenantContext](../06-contracts/tenant-context.md); FR-PDP-001/AC-PDP-001 in [policy DSL](../06-contracts/policy-dsl.md); FR-SECRET-001/AC-SECRET-001 in [secret contract](../06-contracts/secret-management.md); FR-AUDITINTENT-001/AC-AUDITINTENT-001 in [audit](../06-contracts/audit-event.md); FR-BOOTSTRAP-001/AC-BOOTSTRAP-001..002 in [bootstrap](../08-security/local-identity-bootstrap.md); FR-GRAIN-001/AC-GRAIN-001 and FR-METRICAST-001/AC-METRICAST-001 in the semantic/metric DSLs. AC-PHASEONE-001..006 lives in the [Phase 1 spec](../13-development/phase-01-platform-foundation.md). Map these to P1 task tests and POC-02..11; grain/metric tests belong to Gate C, not Phase 1 runtime. All runtime evidence is pending. ADR-036 now accepts architectural separation only.
# Slice 01 implementation evidence

Slice 04.1 adds actual isolated PostgreSQL evidence for AC-FOUNDATION-002 and
FR-FOUNDATION-002/003 (authoritative scoped facts, retained administrative coverage,
foreign/unauthorized/stale denials), FR-BOOTSTRAP-001 (actual atomic candidate platform
grant/replay/race/rollback subset), and FR-AUDITINTENT-001 (mandatory synthetic audit and
session rollback only). See [final report](../13-development/phase-01-slice-04-1-final-validation-report.md)
and [test-ID review](../slice-04-1-final-evidence-review.json):283 passing tests,106 PostgreSQL.
Production policy/grant authority, real operator/recovery/OIDC and durable production audit
acceptance remain incomplete; no full requirement or release-gate satisfaction is inferred.

Slice 04 partial FR-FOUNDATION-001/002/003, AC-FOUNDATION-001/002, SEC-TENANT-001
and FR-WORK-002 mapping is in [report](../13-development/phase-01-slice-04-report.md).
Candidate RBAC/current revocation tests do not satisfy production policy, authoritative
cross-context administrator continuity or durable-audit acceptance.

Slice 03 partial evidence maps FR-IDENT-001/002/003, FR-BOOTSTRAP-001,
AC-BOOTSTRAP-001/002 and authentication/authorization separation to
[report](../13-development/phase-01-slice-03-report.md). Full acceptance remains dependent
on real operator/admin recovery, OIDC/security adapters, membership/policy and durable audit.

Slice 02 adds candidate persistence/mapping and negative database tests for
FR-FOUNDATION-001/003, FR-WORK-002 and SEC-TENANT-001. See
[Slice 02 report](../13-development/phase-01-slice-02-report.md). Database tests remain
unexecuted; no full acceptance, membership revocation or production authorization claim.

Partial domain/fake-port evidence for FR-FOUNDATION-001/003, SEC-TENANT-001 and
AC-FOUNDATION-001/002/003 is mapped in the
[Slice 01 report](../13-development/phase-01-slice-01-report.md).
No full requirement satisfaction, membership revocation, RLS or protected runtime
acceptance is claimed; later P1 tasks and VAL gates remain required.
