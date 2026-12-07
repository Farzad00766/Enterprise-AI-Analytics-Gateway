# Open Issues And Validation

Status: draft engineering specification; no production implementation exists.

## Central technical validation register

All items are **Open / unvalidated**. Owners are accountable roles, not invented assigned people. Evidence and resolution must be recorded before the corresponding gate; no dates/estimates/results are fabricated.

| ID | Question | Owner role | Required evidence/decision | Gate |
|---|---|---|---|---|
| VAL-001 | Technology licensing review | Authorized legal/engineering reviewer | Exact artifacts, upstream license texts, transitive notices and commercial redistribution assessment | Before adding/releasing dependencies |
| VAL-002 | Dependency version compatibility | Build/architecture owner | Pinned Python/Node/driver/UI/analytics matrix and clean reproducible build | Before production dependency selection |
| VAL-003 | MCP protocol compatibility | Integration owner | Selected spec/official SDK versions, auth/session/negotiation/tool-result tests | Before MCP implementation claims |
| VAL-004 | SQL dialect support | Query/connector owner | Per-dialect AST, rewrite, safe-function, read-only and cancellation tests | Before enabling each SQL adapter |
| VAL-005 | Cross-source query limitations | Query/semantic owner | Supported operator/type/join matrix, transfer permission/locality and deny behavior | Before federation capability enabled |
| VAL-006 | Policy enforcement design | Security/Governance owner | Combining/obligation contract, revocation races, row/column enforcement and candidate evaluator review | Before protected execution |
| VAL-007 | Plugin sandbox implementation | Runtime/security owner | Threat-driven process/container/WASM evaluation with breakout/resource tests | Before executable untrusted extensions |
| VAL-008 | BI protocol compatibility | BI owner | Named consumer/version/mode/protocol test including identity and downstream caching | Before P1 BI support claims |
| VAL-009 | Data plane communication security | Security/deployment owner | Workload identity, mTLS/capability replay/audience, expiry and locality design tests | Before control/data-plane dispatch |
| VAL-010 | Performance and capacity targets | Runtime/operator owner | Representative workload, reference hardware and measured admission/latency/resource behavior | Before sizing guidance/release |
| VAL-011 | Production SLOs | Product/operator owner | Approved availability/latency/durability targets, error budgets and alert ownership | Before production release |
| VAL-012 | Air-gapped dependency distribution | Build/deployment owner | Signed offline artifact bundle, notices, installation/upgrade with blocked egress | Before claiming air-gap readiness |
| VAL-013 | Secret storage implementation | Security/operator owner | Selected backend, bootstrap/rotation/revocation/recovery and brokered capability PoCs | Before real credentials |
| VAL-014 | Backup and recovery objectives | Database/operator owner | Approved RPO/RTO, key/material recovery and isolated restore rehearsal | Before production release |
| VAL-015 | Resource publication/revision/package refinements | Domain architecture owner | Review ADR-036/037/038/041/045, snapshot triggers and import transaction compensation | Before persistence mechanics |
| VAL-016 | Local identity and administrator bootstrap | Identity/security owner | Session/password/token design, recovery, rate/replay protection and offline login tests | Before platform foundation enabled |
| VAL-017 | Audit outage and retention | Security/operator owner | Mandatory audit-intent behavior, bounded spool decision, integrity/retention/access tests | Before protected effects |
| VAL-018 | Commercial licensing domain | Product/legal owner | Decide whether entitlement checks exist and preserve offline independence | Before any enforcement added |
| VAL-019 | Resource kinds without detailed schemas | Owning context authors | Dataset/BIPublication/Monitor/Dashboard kind schemas and valid/invalid fixtures | Before kind-specific import/API enabled |

## Scope conflicts resolved by this foundation

P0 schema/revision foundation does not pull P1 configuration import/export into P0. P0 charts do not imply P1 dashboard building. P0 isolated execution does not imply a P1 runnable scheduler or P2 distributed planes. P0 security denies BI/export where adapters are absent; positive adapter/extraction tests remain P1. Mandatory uniform lifecycle/human approval are rejected. No pre-existing architecture conflict was found during inspection.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 individual reconciliation

The original nineteen rows above are preserved verbatim as the baseline owner/evidence/gate commitments. Their current detailed dispositions, severity, phase, related ADRs/specifications, evidence gaps, resolution criteria and actions are in the [complete coverage report](technical-validation-coverage.md) and [machine-readable coverage](validation-coverage.json). These are a detailed view of this register, not a competing issue numbering system. No original issue was removed, merged, renumbered or resolved by this phase.

Critical VAL-006/013/016/017 remain blockers at policy effects, real credentials, authentication/bootstrap and required audit effects respectively. Pure domain/fake-port work can be reviewed independently. VAL-019 now has boundary schemas and shape tests, but kind-specific semantics/runtime enablement remain pending. VAL-015 recognizes Accepted ADR-036 separation while preserving proposed lifecycle/publication/revision/package mechanics and P1 import/export.

Issue closure requires actual original evidence and explicit approval. Valid statuses are Open, Design specified, Contract validated, Technical validation pending, Implementation pending, Runtime validation pending and Resolved. A contract test pass can describe a contract's structural state, never close a runtime security issue.
# Slice 01 supplemental evidence

See [Slice 01 report](phase-01-slice-01-report.md) for development dependency provenance,
isolated domain/fake-port tests and partial requirement traceability. VAL-001/002/006/013/016/017
remain open with their original required evidence and approvals unchanged.
Contract review follow-up: canonical identifier regex uses `$`, which may accept a final
newline in JSON Schema validation; domain uses strict full-string matching and rejects it.
Schemas were not changed. Decide whether to tighten the canonical grammar in a separately
reviewed contract change. No new architecture decision or approval is inferred.
