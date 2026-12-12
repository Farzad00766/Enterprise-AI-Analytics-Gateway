# Phase 01 Slice 07.1 — Secret Authority and Audit admission

## Disposition

The candidate uses real Central Policy Engine decisions for the requester and the workload in an explicitly isolated synthetic composition. Durable dual-actor secret admission is blocked by the canonical Audit actor model. Current PostgreSQL Audit capabilities also reject Workspace scopes. Four candidate tests exercise only the existing organization capability and the rejection boundary. No live database operation ran during implementation.

The [owner decisions and source reconciliation](slice-07-1-owner-decisions.md) record SEC-OWNER-01 through SEC-OWNER-04 and QF-07-001. The [Slice 07.1 threat delta](slice-07-1-secret-threat-delta.md) records verification and residual risk. All 33 original worktree changes matched the immediate validation inventory before edits. The published Git and historical evidence bindings remain authoritative.

## Requester, workload and target authority

The isolated Governance catalogue adds `resource.read` for the enrolled read-only target and `secret.use` for credential use at that exact resource. Existing persisted permissions and role bindings are untouched. The resource request cannot select a policy revision or create target facts. The PAP supplies fixed revisions. The PIP builds trusted typed facts using the requester Context Resolver, independent workload enrollment and the enrolled resource. Facts pin target ID, type and revision, organization and optional workspace, the exact reference/provider/version, purpose, audience, capability, requester operation and workload revision. The PDP evaluates independent subject decisions. The PEP consumes each decision against the same immutable invocation and revalidates the facts. Result-shaping obligations are not enforceable at this credential-use boundary, so an obligation on either decision denies the candidate.

The Workload Authority controller is held by fixture composition and enrolls only runtime principal references. Proof is an opaque instance-local identity, separately validated against a bounded registry with UTC expiry, unique enrollment revisions and revocation. Possession of a human session, a workload name, or a proof from a different controller conveys no workload authority. Workload enrollment does not derive membership from the requester or change the human resolver. Enrollment cannot be reached through ordinary hosts or transports. A compromised trusted process is outside this guarantee.

## Handles and timing

The existing 256-bit bearer and process-local SHA-256 verifier remain. Issuance linearizes at insertion under the state lock after confirmed intent and a renewed authority check. The deadline is the minimum of the 30-second bound and both subjects' authority and decision deadlines. Expiration and record identity are sampled after acquiring the lock. A redemption reserves admission under that lock, releases it while Audit confirms the intent, then compares the same active record and consumes it under the lock. Revocation can win while admission waits and uses the same synchronized active-to-revoked transition. The final pair of authorization checks and deadline check occur after consumption and before provider invocation. In-flight authority may still change after that check. The provider call does not hold a database transaction or the lifecycle lock.

Before confirmed intent, no provider effect occurs. After confirmed intent and before consumption, a crash or revocation can leave unmatched intent. After consumption, failure or ambiguous outcome cannot reactivate the handle. Failure to confirm a terminal event can leave an effect with only pre-effect intent. The broker returns a sanitized uncertainty error and does not retry the provider. On restart, the old handle registry and workload proof registry are gone. These are local concurrency guarantees. A production recovery and reconciliation procedure needs approved evidence standards beyond correlating existing events.

## Audit and persistence

`OrganizationAuditConfirmation` uses the existing append return and a separate readback confirmation through Audit-owned capabilities. Rejected, uncertain or missing confirmation does not authorize an effect. The offline sidecar keeps distinct requester and workload identities alongside the canonical workspace event, without encoding the workload in an unrelated field. This is test evidence only. `BlockedDurableSecretAudit` rejects positive secret admission because one principal field cannot faithfully record both actor roles. The Workspace blocker also exists independently at the Python append boundary and in the applied SQL. Unattributed secret probes cannot use the canonical unresolved-authentication exception.

The applied Audit integrity latch restricts delivery. Its presence does not establish a policy for new protected operations. Audit outage also still blocks confirmed handle revocation through the broker, while revocation at the independent workload controller prevents further validated access. The owner must decide emergency revocation policy and integrity-block admission policy when reviewing durable attribution. No migration, persistent handle state, new grants, direct Audit table access, or new production role is introduced.

## Validation and release boundary

The offline runner enforces immediate Slice 07 parity separately from published parity. The quality runner uses a restricted Git archive, identical installed tools, and comparisons under both the published and current configurations. The [owner-operated handoff](slice-07-1-postgresql-handoff.md) binds every stage to reviewed predecessors, keeps permissions and revision fixed, and verifies historical row commitments. It exercises only the supported Audit capabilities.

| Validation | Result |
|---|---|
| Regression and discovery | Preserved all 827 immediate-baseline IDs. Executed 644 offline tests with 644 passes, zero failures, errors or skips. The 847 discovered IDs include 16 new offline tests and four new PostgreSQL candidates. All 203 PostgreSQL tests remain unexecuted. [Offline evidence](../slice-07-1-offline-candidate02.json) |
| Architecture and quality | 99 modules with zero boundary violations. Candidate lint, formatting and application type checks passed. Equivalent published/current tooling confirmed 68 historical lint diagnostics, 15 historical formatting findings and two historical type errors. No new or configuration-induced diagnostics remain. [QF-07-001 evidence](../slice-07-1-quality-candidate02.json) |
| Foundation | Required JSON Schema and OpenAPI validation passed with zero warnings and errors. The evidence records structural checks only. [Foundation evidence](../slice-07-1-foundation-candidate02-companion.json) |

The initial regression exposed an unintended change to the ordinary action catalogue. The restricted secret-policy opt-in restored the prior default while retaining the existing regression test and its assertions. Neither of the two adapted Slice 07 tests changed its identifier. The scripted unit fixture now receives the workload argument and opts in explicitly, and the graph test now checks the expanded isolated-module allowlist. An independent source review checked the two actual enforcement calls, the separate workload authority, the pre-use audit gate and local lock boundaries. The remaining production race is after the final authority read and before the provider effect.

| Requirement | Evidence and remaining gap |
|---|---|
| P1-012, FR-SECRET-001, AC-SECRET-001 | True requester and workload enforcement, single-use exact binding, outage and redaction behavior in the fixture. Durable credential admission and synthetic rotation/recovery exercises remain open. |
| FR-CONTEXT-001 and VAL-006 | Verified requester context and independent authority with exact current facts in the isolated composition. Live production effects remain gated. |
| VAL-009 and VAL-016 | No data-plane channel, live bootstrap, or deployed workload authentication is enabled. |
| FR-AUDITINTENT-001 and VAL-017 | Offline orchestration and exact role/attribution boundaries reviewed. Applied Audit supports organization evidence only. PostgreSQL candidate tests and durable dual-actor certification remain outstanding. |
| VAL-013 | No external provider, real material, infrastructure selection, encryption, privileged grants or rotation/recovery approval. |

Review the isolated implementation and select the canonical durable actor representation and workspace ownership projection before allowing any positive durable secret operation. P1-011 and P1-012 remain Partial, VAL-013 and VAL-017 remain Open, INT-R03 remains unresolved for production, Gate A remains Blocked, and Production Runtime remains Disabled.
