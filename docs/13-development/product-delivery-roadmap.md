# Product delivery roadmap

## ACC-01 delivery update — 2026-12-19

[ACC-01 bounded engineering acceptance](acc01-owner-engineering-acceptance.md):
Owner runtime and acc01_002 membership upgrade validated; Git publication pending.
This supersedes ACC-01/H05-subscope NOT_STARTED descriptions only for the delivered
ACC-01 integration. It does not complete all H05, FP005 or M1 objectives.
FP005 IN_PROGRESS; overall acceptance NOT_GRANTED; ACC-01-UI_NOT_STARTED.
S07/S08 and later packages retain their separate authorization/acceptance gates.
Gate A BLOCKED; Production DISABLED. Other roadmap scope and historical evidence
remain unchanged.

Current: FP001/002/003 accepted and published; **FP004 formally Owner engineering
accepted, PENDING_OWNER_PUBLICATION**; FP005 NOT_STARTED.
[Authority](fp-004-owner-engineering-acceptance.md). M1/First Release not complete.

Current FP004: dual controlled profiles implemented and protected SQL/HTTP/restart
validated; [engineering closure](fp-004-engineering-closure.md), Owner acceptance
pending. Earlier FP004 blocked notes below are superseded checkpoints.

FP004-D01 dual controlled persistence is Owner-approved. Memory remains functional;
the PostgreSQL implementation is blocked by source-confirmed security-capability
and parity gaps, not complete/pending execution only.
[Disposition](fp-004-dual-profile-assessment.md). No FP-005 begins.

FP-004 controlled vertical integration is implemented and undergoing final targeted
validation under explicit FP004-DEP-01/SEC-01 decisions.
[Scope and limits](fp-004-identity-session.md). No FP-004 Owner acceptance or
FP-005 start is recorded. Gate A BLOCKED; Production DISABLED.

[Product definition](../01-product/first-release-product-definition.md) · [Decisions](product-roadmap-decisions.md) · [Feature Package backlog](feature-package-backlog.md) · [Technical spikes](technical-spike-register.md) · [Engineering reconciliation](roadmap-backlog-reconciliation.md) · [Development workflow](rapid-feature-development.md)

M0 is the accepted engineering baseline, Slice 07.2.7 Candidate02 on main at `beca66df5d03b84ea11a10a9f4d1b9ca1e1feaf8`, tree `b236414571bc6405255afdbd63203da4574dfe6a`, migration `s072_001`. Historical validation recorded 1,049 successful tests (835 offline, 212 canonical PostgreSQL, 2 isolated PostgreSQL Policy). Acceptance is bounded engineering acceptance. [Acceptance record](slice-07-2-final-engineering-acceptance.md)

| Milestone | Approved capability and acceptance boundary |
|---|---|
| M0 — Existing Engineering Baseline | F0 preservation of accepted sources, migrations, and historical evidence. |
| M1 — Runnable Platform | F1 controlled runnable host and management console with scoped management contracts, integrated identity and governance. See [FP-002](fp-002-application-runtime.md) and [FP-003](fp-003-frontend-foundation.md). |
| M2 — Enterprise Data Gateway | PostgreSQL reference connection, scoped catalog and governed single-source query workbench. |
| M3 — AI-ready Tool Gateway | One authorized invocation service shared by versioned REST, dynamic MCP and native consumers, including governed discovery. |
| M4 — Semantic Analytics | Visual semantic design, metrics/dimensions, deterministic planner and one validated primary backend behind a replaceable contract. |
| M5 — Enterprise AI Assistant | Provider-agnostic assistant authoring, publication, governed conversation and provenance-rich results. |
| M6 — Extended Enterprise Connectivity | SQL Server, Oracle, Excel, CSV and REST/JSON with capability-specific controls and type/result consistency. |
| M7 — First Release Acceptance | F3 operational identity, secrets, audit, security, capacity, deployment and recovery, with operator and Owner acceptance. |

F2 brings capability-specific infrastructure and security into the relevant packages. F0 through F3 describe foundation maturity. The [architecture phases](development-roadmap.md) describe technical concerns and constraints. The approved product inventory describes delivery slices. It provides neither estimates nor dates. Keep all package splits, merges and sequencing refinements traceable to the original IDs.

The PostgreSQL reference path is the M1–M5 sequencing preference. Other connectors may proceed in parallel when their contracts and gates permit. They are first-release acceptance inputs, while semantic and assistant development can start on the reference path. External OIDC is optional for starting analytical development. Authentication, authorization, recovery, durable audit and secret protection remain required where applicable.

Gate A remains Blocked and Production Runtime Disabled. A runnable development increment uses only separately authorized isolated paths until applicable gates permit real effects. [Readiness gates](readiness-gates.md)

## Current FP-003 delivery disposition

The Product Owner explicitly accepted FP-003 as
`EAAG-FP-003_FRONTEND_FOUNDATION_ENGINEERING_ACCEPTED` within controlled-development
engineering scope. [Formal record and accepted limitations](fp-003-owner-engineering-acceptance.md).
This accepts the shell, 27-component collection, isolated toolchain, development-only
Studio and real FP-002 Health integration, not M1 as a whole, production or identity.
Future frontend packages must inspect/reuse the Component Studio and shared-ui
catalogue before introducing components. FP-004 remains unstarted; Gate A BLOCKED,
Production DISABLED. No change to FP-002's own acceptance record is implied.
