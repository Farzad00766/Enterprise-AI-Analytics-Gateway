# Phase 1 Slice05.1 — Tenant Context Resolver implementation report

## 1. Executive outcome and 2. authorized scope

Isolated P1-009 subset implemented: immutable, authoritative scoped authorization inputs,
not an authorization decision. No P1-010 evaluator, protected endpoint, production startup,
resource authorization or general delegation. PostgreSQL execution remains entirely pending.

## 3. Verified baseline

Starting main and local origin/main both90f1fdfb699fa1c15c67f8dbbb129ae9fd63339e; initial
working tree clean. No fetch/remote server-state claim. Pre-change inventory850 files in
the approved local temporary directory. Fresh baseline177 offline tests passed with no
failures/errors/skips; historical106 PostgreSQL tests were not rerun by the coding agent.

## 4–7. Prerequisites, ADR and ownership review

See [design/prerequisite assessment](slice-05-1-context-resolution.md), including individually
reasoned P1-002/004/005/006/007/008/013 limitations. Prerequisites remain Partial. ADR-060 is
Accepted only for the architecture-owner-approved local shared PostgreSQL coordination
direction; historical rationale/alternatives/evidence and operational exclusions are retained.
Existing canonical contracts, owning repositories, candidate semantics, session expiry and
coordinated mutation foundations are reused. Narrow read-only session projection is necessary
because existing validation updates idle activity. No foreign repositories enter the resolver.
Identity owns session verification, Organization owns scope/membership, Governance owns role
and candidate assembly; persistence coordinates owning projections, host only wires them.

## 8–15. Contracts, identity, scope, membership, candidates and delegation

Domain: eaag_domain.context contains strict ScopeSelector, FactOrigin and immutable
ResolvedTenantContext. Application: eaag_application.context service/ports/mapping.
Identity-owned SessionInputs binds ephemeral opaque inputs; unissued objects and serialized
identity assertions cannot authenticate. Bearer/digest/verifier never enters resolver facts.
Current session, principal and credential version are checked. Local-password human-user
only; all four other canonical principal types deny. Platform denies pending an appropriate
authoritative general platform facts interface. Organization/workspace explicit selectors
require active authoritative ownership/memberships; independent workspace membership is
mandatory. Cross-scope role inheritance and platform-to-tenant inheritance are not invented.
Governance assemble_candidates is shared with management; exact-scope known permissions only.
An empty assignment set gives zero candidates, never Allow. Missing/inconsistent facts deny.
Actor=effective subject; delegation always denies, including a verifier that wrongly returns.
No public schema/OpenAPI field changes; canonical mapping excludes private evidence/TTL.

## 16–18. Consistency, freshness and revalidation

One short REPEATABLE READ READ ONLY snapshot, no advisory mutation locks or tenant GUC
authority. Static owning projections bind each scope read to the current session-derived
principal. No session activity/audit/business writes. Statement timeout5s; transaction closes
before returning immutable values. Isolated configurable1..60s lifetime (default30), capped
by idle/absolute authentication expiry; UTC, exact expiry/backward clock deny. Completion
must precede expiry. Versions identify actual dependency aggregates; no fabricated complete
session epoch. Revalidation freshly resolves and compares full relevant facts, returns a new
reference only if unchanged, otherwise rejects with ConcurrencyConflict; discard/re-resolve.
Provider failure never falls back to the old object. Consistent pre-commit snapshots can become
stale immediately; neither TTL nor Python immutability provides instantaneous revocation.

## 19–21. Database and contracts

Unapplied candidate s051_001 follows s041_003, adds three static read functions/grants and
owning SELECT RLS policies, no context tables/cache. Restricted runtime eaag_s051_context;
three NOLOGIN read owners. Detailed SELECT/schema/nested-EXECUTE/PUBLIC/search-path and
temporary ownership-transfer privilege matrix is in the design. No dependencies added or
installed; dependency locks and applied migrations must remain unchanged. Production grant
approval is not claimed. User-only forward provisioning validates the disposable marker,
baseline and existing role configuration; no credential rotation or destructive reset.

## 22–26. Executed validation versus pending evidence

- Baseline:177/177 offline, zero failures/errors/skips.
- Current offline regression:217/217, including37 context tests and3 new architecture tests;
  original177 remain. Earlier209-test and32-context results are retained, not overwritten.
- Ruff check/format, Mypy94 source files, import graph67 modules and pip check passed.
- Foundation JSON Schema/OpenAPI/structural validation passed, errors/warnings empty.
- New PostgreSQL scenarios:19 authored, not executed. Includes real Identity login, positive
  scope reads, memberships/workspaces, logout/disablement, assignment/role change, bounded
  independent-connection snapshot schedules, pool/error reuse, direct-access/role/ACL checks.
- Full combined discovered scope342:217 offline +106 historical PostgreSQL +19 new.
  Discovery executes no fixtures/connections and is not a PostgreSQL result. Baseline ID
  preservation and source/historical integrity are recorded in separate artifacts.

See [offline results](../slice-05-1-review-offline-results.json),
[quality evidence](../slice-05-1-review-quality-results.json),
[initial Foundation evidence](../slice-05-1-foundation-attempt01-results.json) and
[security acceptance matrix](slice-05-1-security-acceptance.md).

Architecture26 and contract/parity41 tests also pass as overlapping targeted suites; they
are not added again to the217-test total. [ID parity](../slice-05-1-baseline-id-parity.json)
confirms all original283 IDs remain. [Dependency evidence](../slice-05-1-dependency-evidence.json)
records unchanged locks/no added dependency. [Integrity inventory](../slice-05-1-final-integrity.json)
compares850 preexisting files:835 unchanged,15 authorized edits, no removed/unexpected changes.
It excludes ignored local configuration, so there is no comparable pre-edit configuration hash.

## 27–28. Inventory, preservation and diagnostics

Machine inventory/integrity evidence compares the pre-edit850-file hashes and Git diff to the
authorized changes. ADR-060/index are intentional exceptions, not preservation failures.
Historical successful/failed evidence, benchmarks, locks, applied migrations, resources/images
and local configuration are not intentionally edited. New runner refuses existing output paths;
new benchmark names follow new evidence filenames. New diagnostics withhold raw driver
tracebacks to avoid credential-binding leakage. Prior Argon2 example exemption is not broadened
or copied. Review exact machine integrity evidence before any declaration of final acceptance.

## 29–31. Disposition and remaining security limitations

P1-009 Partial; prerequisites Partial; P1-010 Not started. VAL-001/002/006/013/016/017 remain
Open. Database syntax, least privilege and concurrency are unverified until real user execution.
No production delegation, OIDC/service authentication, durable audit, secret management,
recovery/operator verification, policy combining, obligations or protected execution. No new
durable audit system; canonical production denial-audit requirements are not satisfied here.

## 32–33. Exact user execution and Slice05.2 readiness

Use the [PowerShell handoff](slice-05-1-execution-handoff.md), first explicitly reviewing the
named synthetic fixture TRUNCATE scope. Do not execute against data needing retention.
Apply/repeat forward-only provisioning, run targeted/context/full regression and Foundation,
retain sanitized successful/failed evidence, then request review. No database or Docker action,
dependency installation, stage/commit/push or background job was performed by the coding agent.

The context/candidate contracts provide a bounded future PIP input. Slice05.2 must separately
review provenance, supported scopes/types, snapshot/TTL/revocation limitations, policy combining,
restrictions, typed obligations and execution/delivery enforcement. Resource authorization and
delegation remain absent. A separate authorized task is mandatory; no production readiness.

Coding-agent disposition: **READY FOR USER POSTGRESQL VALIDATION**, limited to the isolated
handoff and pending the actual user-operated migration, privilege and regression evidence.
