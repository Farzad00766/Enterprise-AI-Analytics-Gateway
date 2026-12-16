# Technical Spike Register

FP004-D01 dual profiles are implemented and formally Owner engineering accepted:
[record](fp-004-owner-engineering-acceptance.md). Publication pending; no new
spike/VAL closure. Retained capacity/security/dependency obligations stay with
the owning teams in the issue register.

FP-004 records narrow Owner-authorized FP004-DEP-01 (existing Argon2 wheel graph)
and FP004-SEC-01 (controlled principal-self policy / process-local atomic profile).
See [integration assessment](fp-004-identity-integration-assessment.md).
These do not select a production persistence/audit backend or close global VAL gates.

Current TS-002 completion authority includes Owner-approved D01/D02/D03/D04.
The [FP-003 Component Studio record](fp-003-component-studio.md) records the
complete 27-component collection, exact isolated Node 26.15.0/npm 11.21.3,
reviewed sources and actual validation. This does not close global VAL-001/002.

TS-002 is completed for FP-003, with D01/D02/D03/D04 finally OWNER_APPROVED,
delivered and covered by [explicit Owner engineering acceptance](fp-003-owner-engineering-acceptance.md).
This supersedes the older planned/unexecuted wording below for TS-002 only;
TS-003 through TS-012 remain planned and unexecuted.

TS-001 is the completed runtime selection and scoped dependency review. Other entries are planned and unexecuted. TS-001 may run within FP-002, and TS-002 may run within FP-003. Capture the findings as part of the parent package review. Separate approval is required when an unresolved material decision or protected operation calls for it. Dependency selection and installation each remain subject to explicit authorization. For other spikes, Owner disposition means approval of the recorded choice and scope before the affected implementation relies on it. Licensing and compatibility review applies to dependency selections. [Decision register](product-roadmap-decisions.md) · [Feature Package backlog](feature-package-backlog.md)

| Spike | Decision | Feature Packages | Prerequisites | Evaluation criteria | Expected evidence | Exit and Owner decision |
|---|---|---|---|---|---|---|
| TS-001 — Backend Runtime and Composition | Select runtime host/composition and lifecycle approach | FP-002/008 | ADR-026/027 and existing isolated host | Startup/shutdown, fail-closed modes, health readiness, compatibility | Small isolated composition proof and dependency matrix | TS-001-D01 OWNER_APPROVED for controlled development. [Scoped evidence](fp-002-dependency-review.md) |
| TS-002 — Velora UI and shadcn/ui Compatibility | Validate exact Velora source/version with shadcn/ui + Tailwind CSS 4 | FP-003/014/024/035 | Approved frontend stack and licensing inventory | Licensing, token mapping, integration, RTL, accessibility, offline assets | Accepted 27-component Studio, source provenance, isolated Node and preserved 107-test engineering evidence | Completed for FP-003; TS-002-D01/D02/D03/D04 finally OWNER_APPROVED, delivered and bounded engineering-accepted. [Final dispositions](ts-002-frontend-technology-decision.md) |
| TS-003 — Operational Secret Backend | Select operational secret backend | FP-010/030/047 | Broker contract and VAL-013 | Bootstrap, rotation, isolation, outage, restore and revocation | Synthetic lifecycle PoC and threat review | Security Owner approves backend before real credentials |
| TS-004 — PostgreSQL Driver and Connector Contract | Choose PostgreSQL driver contract and reference profile | FP-009/011 | Connector SDK and existing PostgreSQL adapter patterns | Read-only, metadata, types, cancel, pooling and licensing | Connector conformance and dialect matrix | Owner approves selected driver and supported contract |
| TS-005 — SQLGlot and SQL Validation | Assess SQLGlot or alternate structural validation | FP-013/038/039 | Reviewed dialect policy and SQL contract | Safe AST, unsafe syntax rejection, parameterization, per-dialect gaps | Positive/negative SQL matrix with dependency evidence | Owner selects validated parser approach |
| TS-006 — Canonical Result Contract and Arrow | Define canonical result and assess Arrow | FP-013/018/036/040 | Result contract and source profiles | Typed values, nulls, precision, timezones, masking and provenance | Interoperability examples and validation report | Owner approves versioned contract and optional transport |
| TS-007 — MCP SDK and Authorization | Select MCP SDK and authorization profile | FP-021/022 | Registry, invocation, identity and VAL-003 | Streamable HTTP, negotiation, discovery, invocation and delegated authorization | Protocol, revocation and generic client conformance | Owner approves runtime choice before MCP decisions |
| TS-008 — Cube versus Native Semantic Planner | Compare Cube Core with native EAAG planner | FP-026/027/029 | Semantic DSL, grain and metrics fixtures and backend boundary | Accuracy, replaceability, policy, source profiles, licensing and offline use | Decision matrix and comparable synthetic workload | Owner selects one primary backend with fallback boundaries |
| TS-009 — React Flow and Semantic Designer | Evaluate React Flow or alternatives | FP-024 | TS-002 and versioned semantic model contract | Accessible editing, RTL, token fit, graph scale and contract mapping | Visual semantic designer prototype and evidence | Owner approves component approach and version |
| TS-010 — LLM Provider Adapters | Assess LLM provider adapter contracts | FP-030/031 | AI SDK, egress policy and synthetic credentials | Provider independence, tool support, data minimization and redacted failures | Mock adapter conformance and provider security matrix | Owner approves supported adapter selection |
| TS-011 — DuckDB and Isolated File/API Processing | Evaluate DuckDB or alternatives for isolated local analytics | FP-040/041/042/043 | Canonical result contracts and approved isolation requirements | File/API types, quotas, sandbox, egress and reproducibility | Synthetic bounded local processing and negative cases | Owner approves runtime before dependent processing |
| TS-012 — Oracle and SQL Server Compatibility | Assess SQL Server and Oracle compatibility | FP-038/039/045 | Connector profile, reference PostgreSQL contract and dialect matrix | Read-only role, metadata, precision, cancellation, redistribution | Per-dialect compatibility and cross-connector evidence | Owner approves each adapter's supported profile |
