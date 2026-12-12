# Technical validation coverage — VAL-001 through VAL-019

Slice07.2 [report](phase-01-slice-07-2-report.md): dual-actor Audit attribution, Workspace scope,
integrity-aware admission and fail-safe revocation are implemented and validated offline only.
The `s072_001` candidate migration and six new PostgreSQL tests remain unexecuted; durable
dual-actor recording and live admission/revocation remain VAL-017/013 evidence gaps. All VAL issues
remain Open.

Slice 06.3 adds user-executed evidence for AUD-LEASE-001 and AUD-VALIDATION-003. The isolated
lease, Audit and full PostgreSQL regressions passed 19/19, 47/47 and 180/180, respectively.
The original 669/669 test process preceded a failed Combined stage. Recovery used that
historical result alongside fresh 510/510 offline execution and Foundation validation.
The final three database stages agreed on all 26 captured tables. AUD-INTEGRITY-002 remains
Open and blocks overall Audit Management acceptance. VAL-017 remains Open.
[Final closeout](phase-01-slice-06-3-closeout-report.md)

Slice06 [final closeout](phase-01-slice-06-final-validation-report.md) independently reviews
actual user28/28 audit,161/161 PostgreSQL and624/624 combined evidence, matching source hashes
and26-table non-empty preservation. VAL-017 gains real isolated storage/atomicity/duplicate/
capacity/access evidence but remains Open: AUD-LEASE-001 confirms expiry-during-lock-wait
fencing failure. [Updated matrix](../slice-06-closeout-val017-review.json) separates executed,
synthetic, incomplete and blocked guarantees. Slice06.3 remediation is required, not implemented.

Slice06 adds [audit foundation evidence](phase-01-slice-06-report.md) to VAL-017 (428 offline
passes; storage/transport/saturation/duplicate/tamper matrices;7 authored PostgreSQL tests).
VAL-017 remains Open: durable delivery, integrity trust anchors, retention and crash durability
are unverified. No issue is closed.

Slice05.2/05.2.1 final closeout adds [successful actual user validation](phase-01-slice-05-2-final-validation-report.md):
2/2 focused policy integration,133/133 PostgreSQL,509/509 combined, zero failures/errors/skips.
VAL-006 gains isolated semantic, obligation and real-resolver integration evidence; production
PEP/row-column/epoch/outage/revocation guarantees, durable audit and external-engine conformance
remain unverified. No issue is closed.

Slice05.2 adds [typed/reference policy evidence](phase-01-slice-05-2-report.md):341 offline
passes,24 traceable semantic rows, isolated synthetic obligation/PEP tests, all378 historical
IDs preserved in472 discovery; no DB test execution. This is not production policy combining,
resource/source authority, external-engine conformance, revocation SLO or gate closure.

Slice05.1 [final user evidence review](phase-01-slice-05-1-final-validation-report.md) contributes
378 passing tests, including131 PostgreSQL and the named privilege/revalidation/continuity
scenarios. VAL-006 receives trusted-input and isolated continuity evidence, not production
policy combining/enforcement, a revocation SLO or exhaustive interleaving proof. No issue is closed;
VAL-001/002/006/013/016/017 and all existing readiness constraints remain open.

Status: no issue is Resolved by documentation or structural validation. Original owner, evidence and gate strings are preserved in the [canonical issue register](open-issues-and-validation.md). [Machine-readable coverage](validation-coverage.json) supplies required fields and is checked automatically.

Each machine disposition also maps concrete related contract paths or an explicit not-applicable explanation for non-wire product/operational decisions. VAL-001/002 now additionally have [29 authoritative candidate metadata records](../10-infrastructure/technology-evidence.json), isolated validator resolver evidence and a successful development `pip check`; none establishes product compatibility or legal approval. Current structural/test results are in [validation](../hardening-validation-results.json) and [test evidence](../hardening-test-results.json). All original resolution criteria and gates remain in force.

## VAL-001 — Technology licensing review

Slice 02 supplementary evidence for VAL-001/002/006/015:
[implementation report](phase-01-slice-02-report.md). Registry metadata/artifact hashes
and fresh Windows installation are measured, not legal approval. PostgreSQL tests are
implemented but pending user execution. Original evidence, status and gates below remain.

**Original description:** Technology licensing review. **Owner:** Authorized legal/engineering reviewer. **Original required evidence:** Exact artifacts, upstream license texts, transitive notices and commercial redistribution assessment. **Original gate:** Before adding/releasing dependencies.

**Classification:** Technical validation required; severity High; phase 1, all releases; readiness A / production; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Build, all dependency consumers. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-027, ADR-032.

**Specification:** [owner specification](../10-infrastructure/technology-evaluation.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Approve exact artifacts, transitive licenses/notices, redistribution and SBOM with authorized legal/engineering review. **Required tests:** Acquire upstream license texts for pinned wheels/npm/container layers; compare transitive notices and offline redistribution obligations.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** No license/legal approval, SBOM or released artifact review exists.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before adding/releasing dependencies. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Approve exact artifacts, transitive licenses/notices, redistribution and SBOM with authorized legal/engineering review; execute Acquire upstream license texts for pinned wheels/npm/container layers; compare transitive notices and offline redistribution obligations.

## VAL-002 — Dependency version compatibility

**Original description:** Dependency version compatibility. **Owner:** Build/architecture owner. **Original required evidence:** Pinned Python/Node/driver/UI/analytics matrix and clean reproducible build. **Original gate:** Before production dependency selection.

**Classification:** Technical validation required; severity High; phase 1, later candidate phases; readiness A; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Build and deployment. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-027, ADR-028, ADR-032.

**Specification:** [owner specification](../10-infrastructure/technology-evaluation.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Approve reproducible Python/Node/driver/OS/architecture matrix with lock/integrity and upgrade policy. **Required tests:** Clean locked installs, pip/npm consistency, reproducible offline builds, supported OS/container architectures and vulnerability triage.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. Local validator dependency resolution/test evidence only. **Missing evidence:** Only documentation-validator venv resolved/tested locally; product dependencies and OS matrix unvalidated.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before production dependency selection. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Approve reproducible Python/Node/driver/OS/architecture matrix with lock/integrity and upgrade policy; execute Clean locked installs, pip/npm consistency, reproducible offline builds, supported OS/container architectures and vulnerability triage.

## VAL-003 — MCP protocol compatibility

**Original description:** MCP protocol compatibility. **Owner:** Integration owner. **Original required evidence:** Selected spec/official SDK versions, auth/session/negotiation/tool-result tests. **Original gate:** Before MCP implementation claims.

**Classification:** Technical validation required; severity High; phase 5; readiness E; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** AI Tool Management. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-010, ADR-011, ADR-012, ADR-033.

**Specification:** [owner specification](../05-subsystems/mcp-gateway.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Choose official SDK/spec/transport/auth versions before protocol support claim. **Required tests:** Initialize/negotiation, auth/session reuse, capability negotiation, filtered discovery, typed inputs/result/error representation and original consumer identity propagation across logical endpoints.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** No MCP SDK selected or interoperability test executed.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before MCP implementation claims. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Choose official SDK/spec/transport/auth versions before protocol support claim; execute Initialize/negotiation, auth/session reuse, capability negotiation, filtered discovery, typed inputs/result/error representation and original consumer identity propagation across logical endpoints.

## VAL-004 — SQL dialect support

**Original description:** SQL dialect support. **Owner:** Query/connector owner. **Original required evidence:** Per-dialect AST, rewrite, safe-function, read-only and cancellation tests. **Original gate:** Before enabling each SQL adapter.

**Classification:** Security validation required; severity Critical; phase 2/4; readiness B / D; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Data Connectivity, Analytical Query. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-018, ADR-031, ADR-046.

**Specification:** [owner specification](../08-security/query-security.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Approve each dialect/driver supported safety/type/operator surface or keep adapter disabled. **Required tests:** PostgreSQL/T-SQL/Oracle AST and safe rewrite, bind/read-only accounts, unsafe functions/file/network/database-link restrictions, cancel/timeout/row-byte limits and RLS/columns.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** No driver/server AST or enforcement proof.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before enabling each SQL adapter. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Approve each dialect/driver supported safety/type/operator surface or keep adapter disabled; execute PostgreSQL/T-SQL/Oracle AST and safe rewrite, bind/read-only accounts, unsafe functions/file/network/database-link restrictions, cancel/timeout/row-byte limits and RLS/columns.

## VAL-005 — Cross-source query limitations

**Original description:** Cross-source query limitations. **Owner:** Query/semantic owner. **Original required evidence:** Supported operator/type/join matrix, transfer permission/locality and deny behavior. **Original gate:** Before federation capability enabled.

**Classification:** Security validation required; severity High; phase 3/4; readiness C / D; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Semantic Modeling, Analytical Query. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-005, ADR-008, ADR-031, ADR-046.

**Specification:** [owner specification](../06-contracts/semantic-dsl.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Define allowed cross-source operator/type/locality/transfer surface; reject all unsupported combinations. **Required tests:** Join/filter/group/sort precision/timezone, transfer rights, temporary storage/materialization, quota/mask/inference and deny behavior.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** No engine/operator federation compatibility measured.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before federation capability enabled. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Define allowed cross-source operator/type/locality/transfer surface; reject all unsupported combinations; execute Join/filter/group/sort precision/timezone, transfer rights, temporary storage/materialization, quota/mask/inference and deny behavior.

## VAL-006 — Policy enforcement design

Current isolated implementation: [Slice05.2 report](phase-01-slice-05-2-report.md),
[semantic matrix](../slice-05-2-semantic-acceptance.json) and
[Proposed decisions](slice-05-2-policy-decisions.md). Deterministic bounded single-revision
reference evaluation, typed facts, supported max-rows synthetic capability and one-use local
enforcement are tested. Full mandatory constraint selection/combining, analytics action
catalogue, real resource/PEP/audit adapters, policy epochs, external evaluator comparison and
transaction-bound production revocation remain missing. VAL-006 stays Open.

Slice 04.1 [final evidence review](phase-01-slice-04-1-final-validation-report.md) confirms
283 passing tests, including106 real PostgreSQL integration cases and20 coordination cases.
Authoritative eligibility, cross-context administrator races, actual local bootstrap,
session/audit rollback and named restricted-role denials are now exercised after s041_003.
The earlier [incremental matrix](../slice-04-1-validation-matrix.json) records the historical
pre-execution state and is preserved unchanged. Original VAL-001/002/006/013/016/017
acceptance remains unsatisfied: final PDP/obligations/PEPs, real secrets/operator/OIDC/
emergency recovery, durable audit and production approvals remain missing. No issue is closed.

Slice 04 adds isolated membership/role/delegation/RLS and enrolled-continuity race evidence,
not full Policy Engine acceptance: [report](phase-01-slice-04-report.md),
[incremental matrix](../slice-04-validation-matrix.json). Original criteria/status/gates remain.

**Original description:** Policy enforcement design. **Owner:** Security/Governance owner. **Original required evidence:** Combining/obligation contract, revocation races, row/column enforcement and candidate evaluator review. **Original gate:** Before protected execution.

**Classification:** Security validation required; severity Critical; phase 1 protected effects; 4 analytical obligations; readiness A / D / F; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Data Governance and every PEP. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-020, ADR-021, ADR-039, ADR-046.

**Specification:** [owner specification](../06-contracts/policy-dsl.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Review restrictive composition, trusted attributes, enforceable obligations, lease/revocation and evaluator port. **Required tests:** Compare basic evaluator/OPA; REST/MCP/query/pipeline/AI/BI denials, concurrent policies, stale context, revocation mid-run, cache invalidation, row/column masks/destination/unknown obligation tests.

**Available evidence:** Foundation design/structural contracts plus the scoped Slice05.2 offline evaluator/security matrix above. **Missing evidence:** Production evaluator/PEPs, complete restrictive combining and obligation enforcement, revocation/epoch integration and external-engine conformance; no production runtime evidence.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before protected execution. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Review restrictive composition, trusted attributes, enforceable obligations, lease/revocation and evaluator port; execute Compare basic evaluator/OPA; REST/MCP/query/pipeline/AI/BI denials, concurrent policies, stale context, revocation mid-run, cache invalidation, row/column masks/destination/unknown obligation tests.

## VAL-007 — Plugin sandbox implementation

**Original description:** Plugin sandbox implementation. **Owner:** Runtime/security owner. **Original required evidence:** Threat-driven process/container/WASM evaluation with breakout/resource tests. **Original gate:** Before executable untrusted extensions.

**Classification:** Security validation required; severity Critical; phase before executable extensions; P2 third-party; readiness F / extension enablement; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Extension/Execution Management. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-014, ADR-024, ADR-026.

**Specification:** [owner specification](../08-security/plugin-isolation.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Select threat-appropriate process/container/WASM boundary and broker model. **Required tests:** Filesystem/network/secret/process denial, CPU/memory/time/disk limits, signed artifact verification, tenant reuse, emergency kill, breakout and exhaustion resistance.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** No sandbox selected or hostile plugin executed.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before executable untrusted extensions. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Select threat-appropriate process/container/WASM boundary and broker model; execute Filesystem/network/secret/process denial, CPU/memory/time/disk limits, signed artifact verification, tenant reuse, emergency kill, breakout and exhaustion resistance.

## VAL-008 — BI protocol compatibility

**Original description:** BI protocol compatibility. **Owner:** BI owner. **Original required evidence:** Named consumer/version/mode/protocol test including identity and downstream caching. **Original gate:** Before P1 BI support claims.

**Classification:** Technical validation required; severity High; phase P1 BI phase; readiness BI phase (not A); status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** BI Integration. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-017, ADR-033.

**Specification:** [owner specification](../05-subsystems/bi-connector-framework.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Select named consumer/version/protocol/mode and identity/cache/export guarantees. **Required tests:** Live/import/extract/refresh/dataset/schema/metric/downstream-cache tests, destination grants, row/mask preservation and revocation behavior.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** No Power BI/Tableau/other compatibility verified.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before P1 BI support claims. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Select named consumer/version/protocol/mode and identity/cache/export guarantees; execute Live/import/extract/refresh/dataset/schema/metric/downstream-cache tests, destination grants, row/mask preservation and revocation behavior.

## VAL-009 — Data plane communication security

**Original description:** Data plane communication security. **Owner:** Security/deployment owner. **Original required evidence:** Workload identity, mTLS/capability replay/audience, expiry and locality design tests. **Original gate:** Before control/data-plane dispatch.

**Classification:** Security validation required; severity Critical; phase 4 dispatch; readiness D; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Execution/Deployment Management. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-022, ADR-023, ADR-026, ADR-039.

**Specification:** [owner specification](../08-security/plane-communication.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Select workload mutual authentication, capability integrity/audience/expiry/replay and key lifecycle without premature mesh. **Required tests:** Authorized local dispatch/result; reject unknown worker, forged tenant, wrong audience, expired/replayed/tampered job, foreign plane/result, rotation/outage and revocation races.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** Secure plane design only; no authenticated-channel runtime tests.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before control/data-plane dispatch. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Select workload mutual authentication, capability integrity/audience/expiry/replay and key lifecycle without premature mesh; execute Authorized local dispatch/result; reject unknown worker, forged tenant, wrong audience, expired/replayed/tampered job, foreign plane/result, rotation/outage and revocation races.

## VAL-010 — Performance and capacity targets

**Original description:** Performance and capacity targets. **Owner:** Runtime/operator owner. **Original required evidence:** Representative workload, reference hardware and measured admission/latency/resource behavior. **Original gate:** Before sizing guidance/release.

**Classification:** Technical validation required; severity High; phase performance PoCs by phase; release; readiness Production / D capacity; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Execution Management, Observability. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-023, ADR-026, ADR-059.

**Specification:** [owner specification](../10-infrastructure/capacity-planning.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Approve representative workloads/reference environment and capacity acceptance targets. **Required tests:** Synthetic metadata/semantic/SQL/DAG/MCP/AI workloads; measure concurrent users/jobs, admission/queue saturation/cancel, CPU/memory/storage/network and percentile latency.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** No benchmark, hardware sizing or production capacity target approved.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before sizing guidance/release. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Approve representative workloads/reference environment and capacity acceptance targets; execute Synthetic metadata/semantic/SQL/DAG/MCP/AI workloads; measure concurrent users/jobs, admission/queue saturation/cancel, CPU/memory/storage/network and percentile latency.

## VAL-011 — Production SLOs

**Original description:** Production SLOs. **Owner:** Product/operator owner. **Original required evidence:** Approved availability/latency/durability targets, error budgets and alert ownership. **Original gate:** Before production release.

**Classification:** Product clarification required; severity High; phase 9 release; readiness Production; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Observability, Deployment Management. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-023, ADR-048, ADR-059.

**Specification:** [owner specification](../10-infrastructure/service-level-objectives.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Approve deployment-specific SLI/SLO windows, budgets, alerts and incident ownership. **Required tests:** Instrument availability/auth/API/admission/query/queue latency, metadata/result/audit durability and error/saturation; distinguish source/LLM from platform overhead.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** Measurement model only; no numeric production SLO or availability evidence.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before production release. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Approve deployment-specific SLI/SLO windows, budgets, alerts and incident ownership; execute Instrument availability/auth/API/admission/query/queue latency, metadata/result/audit durability and error/saturation; distinguish source/LLM from platform overhead.

## VAL-012 — Air-gapped dependency distribution

**Original description:** Air-gapped dependency distribution. **Owner:** Build/deployment owner. **Original required evidence:** Signed offline artifact bundle, notices, installation/upgrade with blocked egress. **Original gate:** Before claiming air-gap readiness.

**Classification:** Technical validation required; severity High; phase air-gap claim; release packaging; readiness Production air-gap; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Build, Deployment Management. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-001, ADR-023, ADR-027, ADR-033.

**Specification:** [owner specification](../10-infrastructure/air-gapped-deployment.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Approve offline artifact chain, local identity/secrets and no external activation/telemetry requirements. **Required tests:** Block egress/DNS; install/upgrade/rollback signed wheels/npm/images/drivers/extension bundles with lockfiles/SBOM/notices; test local optional models.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** No blocked-egress install/upgrade rehearsal.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before claiming air-gap readiness. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Approve offline artifact chain, local identity/secrets and no external activation/telemetry requirements; execute Block egress/DNS; install/upgrade/rollback signed wheels/npm/images/drivers/extension bundles with lockfiles/SBOM/notices; test local optional models.

## VAL-013 — Secret storage implementation

**Original description:** Secret storage implementation. **Owner:** Security/operator owner. **Original required evidence:** Selected backend, bootstrap/rotation/revocation/recovery and brokered capability PoCs. **Original gate:** Before real credentials.

**Classification:** Security validation required; severity Critical; phase 1 before real credentials; readiness A credentials / protected effects; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Secret Management. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-020, ADR-023, ADR-024, ADR-039.

**Specification:** [owner specification](../06-contracts/secret-management.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Select offline-compatible provider, key custody/bootstrap, scoped broker, rotation/revocation/recovery and outage design. **Required tests:** Compare managed encrypted store/enterprise vault/OS store; test tenant/audience/expiry, canary redaction, audit, synthetic rotation/revoke/recovery/backup and provider outage.

**Available evidence:** Phase 0.1 structural contracts plus the [Slice 07 isolated candidate](phase-01-slice-07-report.md) with process-local handle and synthetic provider evidence. **Missing evidence:** Positive central policy enforcement, durable secret Audit participation, workload proof, backend and key custody, rotation and recovery.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before real credentials. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Select offline-compatible provider, key custody/bootstrap, scoped broker, rotation/revocation/recovery and outage design; execute Compare managed encrypted store/enterprise vault/OS store; test tenant/audience/expiry, canary redaction, audit, synthetic rotation/revoke/recovery/backup and provider outage.

## VAL-014 — Backup and recovery objectives

**Original description:** Backup and recovery objectives. **Owner:** Database/operator owner. **Original required evidence:** Approved RPO/RTO, key/material recovery and isolated restore rehearsal. **Original gate:** Before production release.

**Classification:** Technical validation required; severity Critical; phase 9 production release; readiness Production; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Deployment, Secret, Audit Management. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-023, ADR-039, ADR-041, ADR-048.

**Specification:** [owner specification](../10-infrastructure/backup-and-recovery.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Approve RPO/RTO, key custody, scope/retention and restore order before production. **Required tests:** Consistent encrypted PG/config/revision/policy/secret/key/dataset/artifact/audit/extension backup; isolated integrity/version/tenant restore and measured recovery.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** No RPO/RTO approval or successful restore rehearsal.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before production release. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Approve RPO/RTO, key custody, scope/retention and restore order before production; execute Consistent encrypted PG/config/revision/policy/secret/key/dataset/artifact/audit/extension backup; isolated integrity/version/tenant restore and measured recovery.

## VAL-015 — Resource publication/revision/package refinements

**Original description:** Resource publication/revision/package refinements. **Owner:** Domain architecture owner. **Original required evidence:** Review ADR-036/037/038/041/045, snapshot triggers and import transaction compensation. **Original gate:** Before persistence mechanics.

**Classification:** Architecture decision required; severity Medium; phase 1 only affected mechanics; P1 packages; readiness A specific persistence / P1 import; status **Design specified**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Resource owners, Configuration Management. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-036, ADR-037, ADR-038, ADR-041, ADR-045.

**Specification:** [owner specification](../04-domain/resource-versioning.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Review per-resource snapshot triggers, publication concurrency/withdraw/rollback and package import compensation. **Required tests:** Draft edit/version races, immutable dependency closure, concurrent publish, authorized rollback/withdrawal; P1 preview/conflicts/apply/partial failure compensation.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** ADR-036 direction now accepted; other mechanics proposed; no publication/import implementation tests.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before persistence mechanics. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Review per-resource snapshot triggers, publication concurrency/withdraw/rollback and package import compensation; execute Draft edit/version races, immutable dependency closure, concurrent publish, authorized rollback/withdrawal; P1 preview/conflicts/apply/partial failure compensation.

## VAL-016 — Local identity and administrator bootstrap

Slice 03 actual isolated evidence is assessed in the [matrix](../slice-03-val016-matrix.json)
and [implementation report](phase-01-slice-03-report.md). The original criteria, owner and
effect gate below are unchanged. No Resolution or production authentication approval is inferred.

**Original description:** Local identity and administrator bootstrap. **Owner:** Identity/security owner. **Original required evidence:** Session/password/token design, recovery, rate/replay protection and offline login tests. **Original gate:** Before platform foundation enabled.

**Classification:** Security validation required; severity Critical; phase 1 before platform enablement; readiness A authentication enablement; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Identity/Organization Management. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-007, ADR-020, ADR-023, ADR-039.

**Specification:** [owner specification](../08-security/local-identity-bootstrap.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Review one-time local bootstrap, password/session/token/OIDC/recovery and emergency access design. **Required tests:** Race/replay/expire bootstrap, last-admin/self-grant, hash/session/key/credential revocation, rate limits/brute force, claim mapping/offline/IdP outage/local recovery.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** Detailed security design only; no authentication/bootstrap runtime.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before platform foundation enabled. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Review one-time local bootstrap, password/session/token/OIDC/recovery and emergency access design; execute Race/replay/expire bootstrap, last-admin/self-grant, hash/session/key/credential revocation, rate limits/brute force, claim mapping/offline/IdP outage/local recovery.

## VAL-017 — Audit outage and retention

**Original description:** Audit outage and retention. **Owner:** Security/operator owner. **Original required evidence:** Mandatory audit-intent behavior, bounded spool decision, integrity/retention/access tests. **Original gate:** Before protected effects.

**Classification:** Security validation required; severity Critical; phase 1 before protected effects; readiness A audit effects; status **Technical validation pending**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Audit Management, every sensitive owner. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-020, ADR-039, ADR-048.

**Specification:** [owner specification](../06-contracts/audit-event.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Approve durable-intent semantics, integrity/retention/access and bounded spool behavior. **Required tests:** Atomic intent rollback, transport/storage failure, saturation/overflow, duplicate/reorder/crash recovery, tamper detection and secret redaction.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** Strict event schema/outage design only; no audit persistence/recovery test.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before protected effects. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Approve durable-intent semantics, integrity/retention/access and bounded spool behavior; execute Atomic intent rollback, transport/storage failure, saturation/overflow, duplicate/reorder/crash recovery, tamper detection and secret redaction.

## VAL-018 — Commercial licensing domain

**Original description:** Commercial licensing domain. **Owner:** Product/legal owner. **Original required evidence:** Decide whether entitlement checks exist and preserve offline independence. **Original gate:** Before any enforcement added.

**Classification:** Product clarification required; severity Medium; phase only if commercial enforcement approved; readiness Commercial enablement (not A); status **Design specified**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Licensing, Product/legal. **Architectural status:** Unapproved commercial options only. Related ADRs: ADR-001, ADR-023, ADR-034.

**Specification:** [owner specification](../01-product/commercial-entitlement-options.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Explicit product/legal choice whether any deployment/org/feature/capacity/extension/offline entitlement exists. **Required tests:** If adopted, offline signature/key/expiry/failure tests and no mandatory activation/telemetry call.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** No commercial licensing requirement approved; no license enforcement implemented.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before any enforcement added. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Explicit product/legal choice whether any deployment/org/feature/capacity/extension/offline entitlement exists; execute If adopted, offline signature/key/expiry/failure tests and no mandatory activation/telemetry call.

## VAL-019 — Resource kinds without detailed schemas

**Original description:** Resource kinds without detailed schemas. **Owner:** Owning context authors. **Original required evidence:** Dataset/BIPublication/Monitor/Dashboard kind schemas and valid/invalid fixtures. **Original gate:** Before kind-specific import/API enabled.

**Classification:** Contract refinement required; severity Medium; phase 2 dataset; P1/P2 other kinds; readiness B / kind-specific enablement (not A); status **Design specified**. Blocks original gate/effect, not unrelated isolated domain work.

**Affected contexts:** Result Management, BI Integration, Monitoring. **Architectural status:** Accepted direction; implementation choices unverified. Related ADRs: ADR-017, ADR-035, ADR-043, ADR-059.

**Specification:** [owner specification](../06-contracts/resource-schema.md); [validation plan](../10-infrastructure/technical-validation-plan.md). Related contracts: [schema inventory](../06-contracts/schema-inventory.md).

**Required decision:** Review owner-specific Dataset/BIPublication/Monitor/Dashboard semantics before enabling API/import. **Required tests:** Shape examples and malformed cases now; future reference/revision/authorization/positive adapter/node tests per kind.

**Available evidence:** Existing foundation design plus Phase 0.1 structural contracts; see baseline/current validation outputs. No product runtime evidence. **Missing evidence:** Boundary schemas added; semantic/resource runtime and full feature configurations remain unimplemented.

**Implementation dependencies:** Owning context contracts and reviewed dependency/security adapter choices; retain original gate: Before kind-specific import/API enabled. **Resolution criteria:** Required decision explicitly reviewed and original required evidence plus listed tests actually executed/approved; documentation/schema validation alone is insufficient.

**Remaining actions:** Review owner-specific Dataset/BIPublication/Monitor/Dashboard semantics before enabling API/import; execute Shape examples and malformed cases now; future reference/revision/authorization/positive adapter/node tests per kind.
