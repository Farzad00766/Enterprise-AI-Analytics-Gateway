# BI Access Gateway specification

Status: draft implementation specification; no production implementation exists.

## 1. Purpose

Expose authorized analytical data to approved BI consumers without claiming untested protocol support.

## 2. Scope

P1 basic BI access; P0 must fail closed for absent/unauthorized BI exposure. Interfaces are logical contracts until adapter and compatibility tests are completed.

## 3. Out of scope

General-purpose automation, arbitrary code/HTTP execution, external operational writes and privileges derived from AI output. Advanced capabilities outside the stated priority cannot become implicit P0 dependencies.

## 4. Responsibilities

Accept BI identity, publication and requested access mode; validate caller scope and domain invariants; produce governed dataset, metric export or extraction job. Own this behavior behind an explicit application facade, not behind cross-context table access.

## 5. Domain ownership

Owning bounded context: **BI Integration**. Its aggregate roots own mutable definitions and enforce local invariants. See [context inventory](../04-domain/bounded-contexts.md) for repositories and transaction boundaries. UI/protocol adapters do not own these aggregates.

## 6. Dependencies

Use verified identity, organization/workspace membership, central policy, revision resolution and audit ports. Cross-context reads use owning facades and pinned references. Follow [dependency rules](../13-development/dependency-rules.md); no framework/engine/provider types enter domain models.

## 7. Actors

Authorized workspace members and service accounts invoke allowed operations; administrators configure policy within their own authority. MCP, BI, assistant and UI adapters carry the original verified caller, not an implicitly privileged system identity.

## 8. Functional requirements

- **FR-BI-001:** Expose authorized analytical data to approved BI consumers without claiming untested protocol support; accept only BI identity, publication and requested access mode and return governed dataset, metric export or extraction job.
- **FR-BI-002:** Read, export, extract and downstream cache permissions are distinct; native semantic integration is not equivalent to dataset export.
- **FR-BI-003:** Reject unavailable or unauthorized referenced revisions before execution/publication and record the scoped outcome without disclosing hidden resource details.

## 9. Non-functional requirements

Bound request size, concurrency, retries and execution duration using approved deployment quotas. Propagate correlation and cancellation. Targets are unvalidated until [capacity and SLO review](../13-development/open-issues-and-validation.md), not invented guarantees.

## 10. Domain model

Primary concepts: BIPublication, Extraction, RefreshGrant. Use stable IDs, owning organization, optional workspace, optimistic version and explicit immutable revision references where applicable. Definition, revision, publication and execution are distinct concepts, not a universal shared table.

## 11. Internal components

An application handler coordinates a domain validator, an owning repository/unit-of-work, a policy decision/enforcement adapter and an audit/outbox adapter. Runtime effects use scoped ports. Host-specific parsing and serialization remain outside the domain.

## 12. Interface contracts

Input: BI identity, publication and requested access mode. Output: governed dataset, metric export or extraction job. Use [contract conventions](../06-contracts/contract-conventions.md), [errors](../06-contracts/error-contract.md) and [resource references](../06-contracts/resource-schema.md). Transport details are in the [API conventions](../07-api/api-conventions.md). Unknown fields, invalid types and unenforceable obligations are rejected.

## 13. Execution flows

1. Resolve verified principal and tenant/workspace context.
2. Check action/resource/source policies and required independent exposure permissions.
3. Load pinned dependencies through context facades; validate bipublication invariants.
4. Execute the local use case or submit a scoped isolated job.
5. Recheck output policy, persist owned state/result and record audit/outbox facts.

## 14. Authorization requirements

Default deny; permission is the intersection of membership, resource grants, source rights and organization constraints. Read is not export or AI exposure. Reauthorize at execution and delivery; a published resource, assistant or sharing grant cannot increase the caller's authority.

## 15. Validation rules

Read, export, extract and downstream cache permissions are distinct; native semantic integration is not equivalent to dataset export. Also validate scope consistency, revision existence, optimistic version and quota bounds before accepting effects. JSON Schema validates shape, not referential integrity or authorization.

## 16. Error handling

Deny unsupported protocols and unauthorized extracts; revoke refresh credentials on publication removal. Use stable error codes, sanitized details and a correlation ID. Non-disclosing not-found responses may substitute for forbidden when enumeration is a risk. No raw driver exception or secret-bearing configuration is returned.

## 17. Audit requirements

Record actor, organization/workspace, action, resource/revision, decision ID, outcome and correlation. Record privileged changes and denial events. Never log secrets, raw samples or prompts by default. See [audit security](../08-security/audit-security.md).

## 18. Observability requirements

Emit low-cardinality success/denial/failure/cancellation counters and duration traces for this context. Partition access to telemetry; use internal correlation IDs rather than raw tenant names as public labels. Audit and debug telemetry have separate retention and access rules.

## 19. Failure scenarios

Test policy unavailability, revoked membership, missing revision, stale optimistic version, dependency timeout and output-denial after work starts. Deny unsupported protocols and unauthorized extracts; revoke refresh credentials on publication removal. No failure may fall back to a broader identity or unapproved data destination.

## 20. Testing strategy

Unit-test invariants for BIPublication, Extraction, RefreshGrant; contract-test the input/output and sanitized errors; integration-test owning repository and policy ports. Add cross-organization, cross-workspace, revoked-access, malformed-input and unavailable-dependency cases. See [testing strategy](../11-testing/testing-strategy.md).

## 21. Acceptance criteria

- **AC-BI-001:** An authorized scoped fixture satisfying the invariants produces governed dataset, metric export or extraction job; result references resolve only under current authorization.
- **AC-BI-002:** The same request with foreign tenant, missing permission, invalid revision or forbidden exposure produces no protected data/effect and a sanitized audited denial.
- **AC-BI-003:** A dependency or validation failure follows the documented error behavior without silently expanding authority or reporting incomplete work as complete.

## 22. MVP scope

P1 basic BI access; P0 must fail closed for absent/unauthorized BI exposure. P0 release gates are defined centrally in [MVP acceptance](../12-mvp/mvp-acceptance-criteria.md); tests for P1/P2 contexts are design specifications, not P0 feature gates.

## 23. Future capabilities

Extend the same context facade and versioned contracts rather than adding protocol-specific domain logic. Distributed data planes, advanced analytics and industry packs must preserve scoped authority and provenance.

## 24. Related ADRs

[ADR-017](../adr/ADR-017-bi-connector-framework.md), [ADR-020](../adr/ADR-020-central-policy-engine.md).

## 25. Open technical questions

Before coding, resolve adapter behavior, bounds and review evidence relevant to bi-access-gateway in the [validation register](../13-development/open-issues-and-validation.md). Any change to the declared scope or invariants requires a linked ADR update rather than an undocumented implementation assumption.
