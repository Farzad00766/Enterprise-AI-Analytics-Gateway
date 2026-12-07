# Phase-based architecture readiness gates

Status reflects actual evidence, not document counts. No production runtime exists.

| Gate | Required evidence | Current assessment | Blockers / non-blockers |
|---|---|---|---|
| A — Platform Foundation | Reviewed organization/workspace/identity/membership/context/ownership/PDP/secret/audit contracts; Phase 1 OpenAPI; persistence design; approved essential dependencies; task acceptance | **Blocked** for full protected implementation/enablement | Structural contracts do not satisfy VAL-001/002/006/013/016/017. Pure domain/fake-port work can be authorized separately |
| B — Data Connectivity | Connector/dataset/discovery contracts plus validated secret resolution, metadata permission enforcement and per-dialect read-only tests | **Not evaluated** | VAL-004/013 and connector integration evidence missing; does not block isolated Phase 1 domain work |
| C — Semantic Intelligence | Logical types, entity grain/cardinality/composition, typed metric AST/dependencies and tested plan semantics | **Not evaluated** | Designs refined; Gate C semantic/engine negative tests unexecuted |
| D — Query Execution | Governed SQL/semantic requests, enforceable obligations, context/job/result contracts, secure plane dispatch and engine tests | **Blocked** for execution | VAL-004/005/006/009; no source access or policy-rewrite evidence |
| E — MCP | Selected protocol/official SDK compatibility, endpoint/tool discovery/invocation contracts and caller-bound authorization evidence | **Not evaluated** | VAL-003; multiple logical endpoints preserved, no compatibility claim |
| F — Pipeline and AI | Typed DAG/node contracts plus validated execution isolation, provider/context/exposure/conversation/evidence behavior | **Not evaluated** | Runtime/prompt/egress tests missing; advanced extensions gated independently |

## Separate readiness assessments

Slice 01 evidence: [implementation report](phase-01-slice-01-report.md).
Isolated domain, candidate development tooling and isolated composition are ready for
review within this authorized scope only. Persistence spike is not executed and needs
separate authorization/review; production dependency approval, protected runtime and
production deployment remain blocked. No VAL gate is closed by the 110 synthetic/structural tests.

1. **Engineering Foundation — Ready with non-blocking open issues:** existing structural baseline passes; historical results preserved. This means reviewable engineering artifacts only.
2. **Architecture Hardening — Ready with non-blocking open issues after the recorded structural suite:** directions reconciled, contracts/specifications/readiness artifacts present; open technology/security decisions remain explicitly unverified.
3. **Phase 1 isolated domain implementation — Ready with non-blocking open issues, conditional on explicit human review/authorization:** pure value objects, aggregates, reference validation, fake ports and tests can proceed without source access, real credentials or protected service enablement. This is not authorization to begin automatically.
4. **Phase 1 security infrastructure implementation — Ready with conditions for isolated adapters/spikes; Blocked for production-approved selections:** VAL-001/002 essential dependency review and VAL-006/013/016/017 design/validation must be resolved at their effect gates. Implementing test harnesses does not require the impossible condition that the future runtime already exists.
5. **Protected runtime enablement — Blocked:** VAL-006 current policy/obligation/revocation proof; VAL-013 broker/provider protection before real credentials; VAL-016 bootstrap/login/recovery; VAL-017 durable audit/fail-closed behavior are mandatory.
6. **Future analytical phases — Not evaluated:** Gate B–F require their own PoC/integration evidence. Future capabilities do not delay unrelated pure Phase 1 work.
7. **Production deployment — Blocked:** additionally VAL-010/011/012 where air-gap claimed/014 plus release security, operational recovery, support and dependency legal evidence.

## Gate evaluation rules

Ready means required reviewed artifacts and actual required tests/approvals exist. Ready with non-blocking open issues means remaining issues cannot affect the allowed slice's security/correctness. Blocked identifies missing evidence for the requested effect. Not evaluated is not pass. All status changes cite commands, artifacts, approver disposition and unresolved risks; documentation/schema/PoC planning alone cannot close a validation issue. See [issue coverage](technical-validation-coverage.md) and [hardening report](architecture-hardening-report.md).
