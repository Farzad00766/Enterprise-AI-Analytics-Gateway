# Identity Management specification

Status: draft implementation specification; no production implementation exists.

## 1. Purpose

Authenticate users and service accounts with local platform identity and pluggable enterprise OIDC integration.

## 2. Scope

P0 authentication and service identities; enterprise provider matrix requires validation. Interfaces are logical contracts until adapter and compatibility tests are completed.

## 3. Out of scope

General-purpose automation, arbitrary code/HTTP execution, external operational writes and privileges derived from AI output. Advanced capabilities outside the stated priority cannot become implicit P0 dependencies.

## 4. Responsibilities

Accept issuer-bound identity token or approved local login; validate caller scope and domain invariants; produce verified principal and membership references. Own this behavior behind an explicit application facade, not behind cross-context table access.

## 5. Domain ownership

Owning bounded context: **Identity Management**. Its aggregate roots own mutable definitions and enforce local invariants. See [context inventory](../04-domain/bounded-contexts.md) for repositories and transaction boundaries. UI/protocol adapters do not own these aggregates.

## 6. Dependencies

Use verified identity, organization/workspace membership, central policy, revision resolution and audit ports. Cross-context reads use owning facades and pinned references. Follow [dependency rules](../13-development/dependency-rules.md); no framework/engine/provider types enter domain models.

## 7. Actors

Authorized workspace members and service accounts invoke allowed operations; administrators configure policy within their own authority. MCP, BI, assistant and UI adapters carry the original verified caller, not an implicitly privileged system identity.

## 8. Functional requirements

- **FR-IDENT-001:** Authenticate users and service accounts with local platform identity and pluggable enterprise OIDC integration; accept only issuer-bound identity token or approved local login and return verified principal and membership references.
- **FR-IDENT-002:** Validate issuer, audience, expiry and replay protection; never accept caller-supplied tenant headers as authority.
- **FR-IDENT-003:** Reject unavailable or unauthorized referenced revisions before execution/publication and record the scoped outcome without disclosing hidden resource details.

## 9. Non-functional requirements

Bound request size, concurrency, retries and execution duration using approved deployment quotas. Propagate correlation and cancellation. Targets are unvalidated until [capacity and SLO review](../13-development/open-issues-and-validation.md), not invented guarantees.

## 10. Domain model

Primary concepts: Identity, ServiceAccount, Session. Use stable IDs, owning organization, optional workspace, optimistic version and explicit immutable revision references where applicable. Definition, revision, publication and execution are distinct concepts, not a universal shared table.

## 11. Internal components

PrincipalMapper maps issuer/subject; LocalAuthenticationAdapter and OIDCAdapter authenticate; SessionService and ServiceAccountService manage bounded credentials; BootstrapCoordinator consumes one-time local authorization atomically. Host adapters implement ports, not domain invariants.

## 12. Interface contracts

Input: issuer-bound identity token or approved local login. Output: verified principal and membership references. Use [contract conventions](../06-contracts/contract-conventions.md), [errors](../06-contracts/error-contract.md) and [resource references](../06-contracts/resource-schema.md). Transport details are in the [API conventions](../07-api/api-conventions.md). Unknown fields, invalid types and unenforceable obligations are rejected.

## 13. Execution flows

1. Resolve verified principal and tenant/workspace context.
2. Check action/resource/source policies and required independent exposure permissions.
3. Load pinned dependencies through context facades; validate identity invariants.
4. Execute the local use case or submit a scoped isolated job.
5. Recheck output policy, persist owned state/result and record audit/outbox facts.

## 14. Authorization requirements

Default deny; permission is the intersection of membership, resource grants, source rights and organization constraints. Read is not export or AI exposure. Reauthorize at execution and delivery; a published resource, assistant or sharing grant cannot increase the caller's authority.

## 15. Validation rules

Validate issuer, audience, expiry and replay protection; never accept caller-supplied tenant headers as authority. Also validate scope consistency, revision existence, optimistic version and quota bounds before accepting effects. JSON Schema validates shape, not referential integrity or authorization.

## 16. Error handling

Reject invalid sessions; identity-provider outages never create anonymous access. Use stable error codes, sanitized details and a correlation ID. Non-disclosing not-found responses may substitute for forbidden when enumeration is a risk. No raw driver exception or secret-bearing configuration is returned.

## 17. Audit requirements

Record actor, organization/workspace, action, resource/revision, decision ID, outcome and correlation. Record privileged changes and denial events. Never log secrets, raw samples or prompts by default. See [audit security](../08-security/audit-security.md).

## 18. Observability requirements

Emit low-cardinality success/denial/failure/cancellation counters and duration traces for this context. Partition access to telemetry; use internal correlation IDs rather than raw tenant names as public labels. Audit and debug telemetry have separate retention and access rules.

## 19. Failure scenarios

Test policy unavailability, revoked membership, missing revision, stale optimistic version, dependency timeout and output-denial after work starts. Reject invalid sessions; identity-provider outages never create anonymous access. No failure may fall back to a broader identity or unapproved data destination.

## 20. Testing strategy

Unit-test invariants for Identity, ServiceAccount, Session; contract-test the input/output and sanitized errors; integration-test owning repository and policy ports. Add cross-organization, cross-workspace, revoked-access, malformed-input and unavailable-dependency cases. See [testing strategy](../11-testing/testing-strategy.md).

## 21. Acceptance criteria

- **AC-IDENT-001:** An authorized scoped fixture satisfying the invariants produces verified principal and membership references; result references resolve only under current authorization.
- **AC-IDENT-002:** The same request with foreign tenant, missing permission, invalid revision or forbidden exposure produces no protected data/effect and a sanitized audited denial.
- **AC-IDENT-003:** A dependency or validation failure follows the documented error behavior without silently expanding authority or reporting incomplete work as complete.

## 22. MVP scope

P0 authentication and service identities; enterprise provider matrix requires validation. P0 release gates are defined centrally in [MVP acceptance](../12-mvp/mvp-acceptance-criteria.md); tests for P1/P2 contexts are design specifications, not P0 feature gates.

## 23. Future capabilities

Extend the same context facade and versioned contracts rather than adding protocol-specific domain logic. Distributed data planes, advanced analytics and industry packs must preserve scoped authority and provenance.

## 24. Related ADRs

[ADR-007](../adr/ADR-007-organization-and-workspace-architecture.md), [ADR-020](../adr/ADR-020-central-policy-engine.md).

Detailed invariants, typed interfaces, error behavior, examples and phase-specific acceptance are authoritative in the [refined contract](../08-security/local-identity-bootstrap.md). Required focus: No default password, no unrestricted claim-to-role mapping, disabled/expired/revoked identity denial and one-time/replay-safe bootstrap. Existing stable FR-/AC- identifiers above are retained.

## 25. Open technical questions

Before coding, resolve adapter behavior, bounds and review evidence relevant to identity-management in the [validation register](../13-development/open-issues-and-validation.md). Any change to the declared scope or invariants requires a linked ADR update rather than an undocumented implementation assumption.
