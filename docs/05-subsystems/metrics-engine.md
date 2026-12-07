# Metrics Engine specification

Status: draft implementation specification; no production implementation exists.

## 1. Purpose

Define business measures, dimensions, formulas, time behavior and optional certification.

## 2. Scope

P0 validated metrics and aggregation; certification optional; advanced time semantics require review. Interfaces are logical contracts until adapter and compatibility tests are completed.

## 3. Out of scope

General-purpose automation, arbitrary code/HTTP execution, external operational writes and privileges derived from AI output. Advanced capabilities outside the stated priority cannot become implicit P0 dependencies.

## 4. Responsibilities

Accept semantic revision, expression, grain and filters; validate caller scope and domain invariants; produce validated metric revision and logical calculation. Own this behavior behind an explicit application facade, not behind cross-context table access.

## 5. Domain ownership

Owning bounded context: **Business Metrics**. Its aggregate roots own mutable definitions and enforce local invariants. See [context inventory](../04-domain/bounded-contexts.md) for repositories and transaction boundaries. UI/protocol adapters do not own these aggregates.

## 6. Dependencies

Use verified identity, organization/workspace membership, central policy, revision resolution and audit ports. Cross-context reads use owning facades and pinned references. Follow [dependency rules](../13-development/dependency-rules.md); no framework/engine/provider types enter domain models.

## 7. Actors

Authorized workspace members and service accounts invoke allowed operations; administrators configure policy within their own authority. MCP, BI, assistant and UI adapters carry the original verified caller, not an implicitly privileged system identity.

## 8. Functional requirements

- **FR-METRIC-001:** Define business measures, dimensions, formulas, time behavior and optional certification; accept only semantic revision, expression, grain and filters and return validated metric revision and logical calculation.
- **FR-METRIC-002:** Metric dependencies must be acyclic and grain-compatible; no provider SQL or LLM arithmetic defines authoritative metric semantics.
- **FR-METRIC-003:** Reject unavailable or unauthorized referenced revisions before execution/publication and record the scoped outcome without disclosing hidden resource details.

## 9. Non-functional requirements

Bound request size, concurrency, retries and execution duration using approved deployment quotas. Propagate correlation and cancellation. Targets are unvalidated until [capacity and SLO review](../13-development/open-issues-and-validation.md), not invented guarantees.

## 10. Domain model

Primary concepts: Metric, Formula, Grain, Certification. Use stable IDs, owning organization, optional workspace, optimistic version and explicit immutable revision references where applicable. Definition, revision, publication and execution are distinct concepts, not a universal shared table.

## 11. Internal components

MetricExpressionTypeChecker, UnitAndCurrencyValidator, MetricDependencyResolver, GrainCompatibilityChecker and MetricCompiler own typed business calculations. Time capability dispatch is explicit and phase-gated. Host adapters implement ports, not domain invariants.

## 12. Interface contracts

Input: semantic revision, expression, grain and filters. Output: validated metric revision and logical calculation. Use [contract conventions](../06-contracts/contract-conventions.md), [errors](../06-contracts/error-contract.md) and [resource references](../06-contracts/resource-schema.md). Transport details are in the [API conventions](../07-api/api-conventions.md). Unknown fields, invalid types and unenforceable obligations are rejected.

## 13. Execution flows

1. Resolve verified principal and tenant/workspace context.
2. Check action/resource/source policies and required independent exposure permissions.
3. Load pinned dependencies through context facades; validate metric invariants.
4. Execute the local use case or submit a scoped isolated job.
5. Recheck output policy, persist owned state/result and record audit/outbox facts.

## 14. Authorization requirements

Default deny; permission is the intersection of membership, resource grants, source rights and organization constraints. Read is not export or AI exposure. Reauthorize at execution and delivery; a published resource, assistant or sharing grant cannot increase the caller's authority.

## 15. Validation rules

Metric dependencies must be acyclic and grain-compatible; no provider SQL or LLM arithmetic defines authoritative metric semantics. Also validate scope consistency, revision existence, optimistic version and quota bounds before accepting effects. JSON Schema validates shape, not referential integrity or authorization.

## 16. Error handling

Reject incompatible aggregation and division rules rather than inventing totals. Use stable error codes, sanitized details and a correlation ID. Non-disclosing not-found responses may substitute for forbidden when enumeration is a risk. No raw driver exception or secret-bearing configuration is returned.

## 17. Audit requirements

Record actor, organization/workspace, action, resource/revision, decision ID, outcome and correlation. Record privileged changes and denial events. Never log secrets, raw samples or prompts by default. See [audit security](../08-security/audit-security.md).

## 18. Observability requirements

Emit low-cardinality success/denial/failure/cancellation counters and duration traces for this context. Partition access to telemetry; use internal correlation IDs rather than raw tenant names as public labels. Audit and debug telemetry have separate retention and access rules.

## 19. Failure scenarios

Test policy unavailability, revoked membership, missing revision, stale optimistic version, dependency timeout and output-denial after work starts. Reject incompatible aggregation and division rules rather than inventing totals. No failure may fall back to a broader identity or unapproved data destination.

## 20. Testing strategy

Unit-test invariants for Metric, Formula, Grain, Certification; contract-test the input/output and sanitized errors; integration-test owning repository and policy ports. Add cross-organization, cross-workspace, revoked-access, malformed-input and unavailable-dependency cases. See [testing strategy](../11-testing/testing-strategy.md).

## 21. Acceptance criteria

- **AC-METRIC-001:** An authorized scoped fixture satisfying the invariants produces validated metric revision and logical calculation; result references resolve only under current authorization.
- **AC-METRIC-002:** The same request with foreign tenant, missing permission, invalid revision or forbidden exposure produces no protected data/effect and a sanitized audited denial.
- **AC-METRIC-003:** A dependency or validation failure follows the documented error behavior without silently expanding authority or reporting incomplete work as complete.

## 22. MVP scope

P0 validated metrics and aggregation; certification optional; advanced time semantics require review. P0 release gates are defined centrally in [MVP acceptance](../12-mvp/mvp-acceptance-criteria.md); tests for P1/P2 contexts are design specifications, not P0 feature gates.

## 23. Future capabilities

Extend the same context facade and versioned contracts rather than adding protocol-specific domain logic. Distributed data planes, advanced analytics and industry packs must preserve scoped authority and provenance.

## 24. Related ADRs

[ADR-008](../adr/ADR-008-federated-semantic-architecture.md), [ADR-031](../adr/ADR-031-engine-independent-analytics-core.md), [ADR-052](../adr/ADR-052-optional-metric-certification.md).

Detailed invariants, typed interfaces, error behavior, examples and phase-specific acceptance are authoritative in the [refined contract](../06-contracts/metric-dsl.md). Required focus: Typed AST only, exact decimal/null/zero semantics, acyclic pinned refs, compatible grain and dependency permission propagation. Existing stable FR-/AC- identifiers above are retained.

## 25. Open technical questions

Before coding, resolve adapter behavior, bounds and review evidence relevant to metrics-engine in the [validation register](../13-development/open-issues-and-validation.md). Any change to the declared scope or invariants requires a linked ADR update rather than an undocumented implementation assumption.
