# Execution Runtime specification

Status: draft implementation specification; no production implementation exists.

## 1. Purpose

Run immutable jobs in isolated query/analytics processes with current policy enforcement.

## 2. Scope

P0 isolated query and analytics workers plus separate background jobs; scheduler P1. Interfaces are logical contracts until adapter and compatibility tests are completed.

## 3. Out of scope

General-purpose automation, arbitrary code/HTTP execution, external operational writes and privileges derived from AI output. Advanced capabilities outside the stated priority cannot become implicit P0 dependencies.

## 4. Responsibilities

Accept job envelope, pinned revisions and short-lived scoped execution identity; validate caller scope and domain invariants; produce state transitions, result reference and sanitized failure. Own this behavior behind an explicit application facade, not behind cross-context table access.

## 5. Domain ownership

Owning bounded context: **Execution Management**. Its aggregate roots own mutable definitions and enforce local invariants. See [context inventory](../04-domain/bounded-contexts.md) for repositories and transaction boundaries. UI/protocol adapters do not own these aggregates.

## 6. Dependencies

Use verified identity, organization/workspace membership, central policy, revision resolution and audit ports. Cross-context reads use owning facades and pinned references. Follow [dependency rules](../13-development/dependency-rules.md); no framework/engine/provider types enter domain models.

## 7. Actors

Authorized workspace members and service accounts invoke allowed operations; administrators configure policy within their own authority. MCP, BI, assistant and UI adapters carry the original verified caller, not an implicitly privileged system identity.

## 8. Functional requirements

- **FR-EXEC-001:** Run immutable jobs in isolated query/analytics processes with current policy enforcement; accept only job envelope, pinned revisions and short-lived scoped execution identity and return state transitions, result reference and sanitized failure.
- **FR-EXEC-002:** Resolve current authorization at dispatch and result delivery; enforce time, row, memory, CPU and network limits; tokens are audience-bound.
- **FR-EXEC-003:** Reject unavailable or unauthorized referenced revisions before execution/publication and record the scoped outcome without disclosing hidden resource details.

## 9. Non-functional requirements

Bound request size, concurrency, retries and execution duration using approved deployment quotas. Propagate correlation and cancellation. Targets are unvalidated until [capacity and SLO review](../13-development/open-issues-and-validation.md), not invented guarantees.

## 10. Domain model

Primary concepts: ExecutionJob, Lease, ExecutionAttempt, Cancellation. Use stable IDs, owning organization, optional workspace, optimistic version and explicit immutable revision references where applicable. Definition, revision, publication and execution are distinct concepts, not a universal shared table.

## 11. Internal components

JobAdmissionService, FencedAttemptLeaseManager, WorkloadIdentityVerifier, PolicyRecheckCoordinator, CancellationController and ResultCommitter coordinate durable jobs. Host adapters implement ports, not domain invariants.

## 12. Interface contracts

Input: job envelope, pinned revisions and short-lived scoped execution identity. Output: state transitions, result reference and sanitized failure. Use [contract conventions](../06-contracts/contract-conventions.md), [errors](../06-contracts/error-contract.md) and [resource references](../06-contracts/resource-schema.md). Transport details are in the [API conventions](../07-api/api-conventions.md). Unknown fields, invalid types and unenforceable obligations are rejected.

## 13. Execution flows

1. Resolve verified principal and tenant/workspace context.
2. Check action/resource/source policies and required independent exposure permissions.
3. Load pinned dependencies through context facades; validate executionjob invariants.
4. Execute the local use case or submit a scoped isolated job.
5. Recheck output policy, persist owned state/result and record audit/outbox facts.

## 14. Authorization requirements

Default deny; permission is the intersection of membership, resource grants, source rights and organization constraints. Read is not export or AI exposure. Reauthorize at execution and delivery; a published resource, assistant or sharing grant cannot increase the caller's authority.

## 15. Validation rules

Resolve current authorization at dispatch and result delivery; enforce time, row, memory, CPU and network limits; tokens are audience-bound. Also validate scope consistency, revision existence, optimistic version and quota bounds before accepting effects. JSON Schema validates shape, not referential integrity or authorization.

## 16. Error handling

Lease/retry rules prevent duplicate side effects; cancellation propagates to drivers and cleans temporary artifacts. Use stable error codes, sanitized details and a correlation ID. Non-disclosing not-found responses may substitute for forbidden when enumeration is a risk. No raw driver exception or secret-bearing configuration is returned.

## 17. Audit requirements

Record actor, organization/workspace, action, resource/revision, decision ID, outcome and correlation. Record privileged changes and denial events. Never log secrets, raw samples or prompts by default. See [audit security](../08-security/audit-security.md).

## 18. Observability requirements

Emit low-cardinality success/denial/failure/cancellation counters and duration traces for this context. Partition access to telemetry; use internal correlation IDs rather than raw tenant names as public labels. Audit and debug telemetry have separate retention and access rules.

## 19. Failure scenarios

Test policy unavailability, revoked membership, missing revision, stale optimistic version, dependency timeout and output-denial after work starts. Lease/retry rules prevent duplicate side effects; cancellation propagates to drivers and cleans temporary artifacts. No failure may fall back to a broader identity or unapproved data destination.

## 20. Testing strategy

Unit-test invariants for ExecutionJob, Lease, ExecutionAttempt, Cancellation; contract-test the input/output and sanitized errors; integration-test owning repository and policy ports. Add cross-organization, cross-workspace, revoked-access, malformed-input and unavailable-dependency cases. See [testing strategy](../11-testing/testing-strategy.md).

## 21. Acceptance criteria

- **AC-EXEC-001:** An authorized scoped fixture satisfying the invariants produces state transitions, result reference and sanitized failure; result references resolve only under current authorization.
- **AC-EXEC-002:** The same request with foreign tenant, missing permission, invalid revision or forbidden exposure produces no protected data/effect and a sanitized audited denial.
- **AC-EXEC-003:** A dependency or validation failure follows the documented error behavior without silently expanding authority or reporting incomplete work as complete.

## 22. MVP scope

P0 isolated query and analytics workers plus separate background jobs; scheduler P1. P0 release gates are defined centrally in [MVP acceptance](../12-mvp/mvp-acceptance-criteria.md); tests for P1/P2 contexts are design specifications, not P0 feature gates.

## 23. Future capabilities

Extend the same context facade and versioned contracts rather than adding protocol-specific domain logic. Distributed data planes, advanced analytics and industry packs must preserve scoped authority and provenance.

## 24. Related ADRs

[ADR-022](../adr/ADR-022-control-plane-and-data-plane.md), [ADR-026](../adr/ADR-026-hybrid-modular-architecture.md).

Detailed invariants, typed interfaces, error behavior, examples and phase-specific acceptance are authoritative in the [refined contract](../06-contracts/execution-job.md). Required focus: PostgreSQL authoritative job state, at-least-once deduplication, separate requester/workload identity, late-completion fencing and cancellation cleanup. Existing stable FR-/AC- identifiers above are retained.

## 25. Open technical questions

Before coding, resolve adapter behavior, bounds and review evidence relevant to execution-runtime in the [validation register](../13-development/open-issues-and-validation.md). Any change to the declared scope or invariants requires a linked ADR update rather than an undocumented implementation assumption.
