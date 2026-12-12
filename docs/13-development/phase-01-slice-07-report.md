# Phase 01 Slice 07 — Isolated Secret Management candidate

## Disposition

P1-012 is a partial implementation candidate for architecture-owner review. The typed broker, handle lifecycle, synthetic provider and Audit event projection run in offline tests. The published central Policy Engine has no registered secret-use action or secret-capability PEP. The current context resolver validates isolated human sessions. An independently authenticated production workload and authoritative target-to-binding lookup remain undecided. Positive broker tests use a test permit with real context resolution over fixture facts. The Policy Engine test exercises denial of the proposed action. No host composes the candidate.

P1-011 remains Partial. VAL-013 and VAL-017 remain Open. INT-R03 remains unresolved for production. Gate A remains Blocked and Production Runtime remains Disabled.

## Architecture and traceability

Secret Management owns `SecretReference`, `SecretBinding`, and the broker's handle record. The reference mirrors the canonical purpose, provider, scope and immutable version. The binding adds the exact audience, operation, and target ID and revision. It has closed typed fields and accepts no free-form provider attributes. The canonical contract, schemas and OpenAPI remain the governing contracts. The candidate operates on one test-enrolled binding and workload per instance. It supports the source-read/connect-read-only pair and exact organization or workspace scope. Workload proof is an in-process object identity obtained through fixture composition. The request supplies neither trusted policy references nor an authoritative context. Identity, membership and candidate facts enter through the existing context model. Platform and shared/inherited access are disabled in this candidate.

The [decision register and traceability matrix](slice-07-secret-decisions.md) maps P1-012, FR-SECRET-001, AC-SECRET-001, FR-CONTEXT-001, FR-AUDITINTENT-001 and VAL-013 to implementation and missing evidence. The [threat model](slice-07-secret-threat-model.md) enumerates preventive controls and residual risks.

## Authorization and lifecycle

1. Compare the entire request binding and workload proof to the enrollment. Obtain a fresh test permit for the operation and validate exact scope, origin, correlation, deadline and typed Allow. Reject every unresolved obligation. The owning Governance context must eventually supply the actual decisions.
2. Before probing the provider's pinned version, record confirmed Audit intent. Reject unavailable, missing, or mismatched versions. Before inserting a handle, check current time, expiry and capacity and record issuance intent. Store a SHA-256 verifier of 32 random bytes with the issue snapshot. Python's standard OS entropy is the fixture generator. The bearer object has a redacted representation and rejects standard copy/pickle operations.
3. During redemption or revocation, after authorization, acquire the same process-local lock and sample UTC time. Compare current identity or session, context versions, candidate permissions, policy references and correlation to issuance. Record transition intent and recheck time after the Audit write. The replacement of the active record with consumed or revoked under that lock is the linearization point. The expiry interval includes issuance and excludes the earliest of 30 seconds, the issue context expiry and the issue decision expiry. A losing request cannot invoke the provider.
4. After consumption, obtain a second current permit and compare its authority to the first redemption permit. A change burns the handle and cancels provider use. The provider runs outside the lifecycle lock. Revocation after consumption cannot cancel that attempt. There is an interval between the final authority read and provider invocation, so this is not fencing against concurrent independent authority changes.
5. Append the terminal synthetic provider outcome. Missing or ambiguous completion fails closed and leaves the handle consumed. Keep terminal handle state only until expiry, and bound total in-memory state. Restart invalidates existing handles. There is no process-to-process handoff or ticket serialization.

## Audit, containment, and provider limits

The candidate projects canonical `secret-access` events through the existing Audit application service. The event names the exact enrolled reference/version, the verified tenant and principal, the correlation and a bounded reason. The reason distinguishes provider probe intent, handle transition intent, closure after authorization change, and provider outcomes. Rejected handles are recorded after successful actor/scope resolution. Mismatched or unauthenticated requests are denied before trusted audit attribution. The canonical event restricts unresolved actors to failed authentication events. A production decision must address coverage for unattributed secret probes and routing of workspace events through organization-partitioned durable Audit.

Tests check append and confirmation using the same volatile Audit store. Those results do not prove durable writes, transaction participation, integrity-latch integration, or crash recovery. Before any protected runtime, local persistent mutations must participate with durable audit in the same transaction under ADR-060, with no external provider round trip inside it. Committed intent precedes protected provider use. An unmatched intent signals an uncertain outcome. A terminal write or provider failure never reinserts an active handle.

The provider port has only exact-version availability and exact-operation operations. A synthetic provider must be explicitly opted in and invokes a local adapter simulation. Secret material exists inside that implementation and is absent from application results. The only provider result is a closed status. The broker detaches provider errors and never copies provider exception text into evidence. There is no REST, MCP, LLM or plugin surface or fallback to environment credentials. There is no guarantee of memory zeroization or confidentiality against instrumentation, memory inspection, privileged operators or arbitrary code in the trusted process. Live driver redaction, external timeouts and cancellation remain unvalidated.

## Persistence and owner handoff

There is no Slice 07 PostgreSQL schema, privilege change, migration, adapter or new live integration suite. The accepted expected revision is `s064_001`. All 21 migration files remain bound to the previously reviewed fingerprints. No PostgreSQL authorization flags apply to Slice 07.

For offline reproduction in the reviewed checkout, use fresh tags and stop on a nonzero exit, identifier mismatch, unexpected skip or fingerprint mismatch. The runner publishes complete evidence under `docs/slice-07-<stage>-<tag>.json` and uses a companion for the benchmark or Foundation details. The Foundation validator uses an isolated temporary target, preserving historical reports.

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice07_offline.py --stage offline --tag owner-offline01
if ($LASTEXITCODE -ne 0) { throw 'Slice 07 offline validation failed' }
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice07_offline.py --stage foundation --tag owner-foundation01
if ($LASTEXITCODE -ne 0) { throw 'Slice 07 Foundation validation failed' }
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice07_offline.py --stage quality --tag owner-quality01
if ($LASTEXITCODE -ne 0) { throw 'Slice 07 candidate quality validation failed' }
```

The PostgreSQL handoff becomes applicable after the owner approves the need for persistent state, defines the application and database trust split, and reviews the exact audit transaction and authorization semantics. At that point require reviewed preflight, independent verification, a ledger no-op, independently connected concurrency tests, rollback/privilege and RLS assertions, and non-overwriting per-stage evidence. For any fixture writes, allocate fresh scopes and verify exact historical subsets using scoped row identities and canonical digests. A count alone cannot establish preservation. Abort before writes unless the expected revision, privilege matrix, predecessor evidence and historical fingerprints match.

## Recovery and production prerequisites

In the synthetic fixture, provider failure leads to a failed terminal event when the writer is available. If outcome is uncertain, use the invocation's correlation to review intent and terminal evidence. Treat the handle as spent. Recreate fixture composition when restarting a test. Restoration of any real secret, provider failover, key custody, credential bootstrap, versions and overlap, backup recovery and revocation of established sessions require reviewed plans and witnessed exercises under VAL-013. Operator production release also requires the VAL-006, VAL-016 and VAL-017 gates and resolution of INT-R03 for the deployed topology.

## Evidence and recommendation

The [pre-change inventory](../slice-07-prechange.json) records the clean authoritative branch, commit and tree, the accepted evidence hashes and exact historical discovery IDs. The [final offline regression](../slice-07-offline-offline03.json) preserved all 803 historical identifiers. It ran the 604 historical offline and 24 new tests, with 628 passes and zero failures, errors or skips. The 199 PostgreSQL tests were discovered only. The final evidence manifest binds run results and publication-candidate bytes. Repository-wide lint, format and type findings in the historical Audit baseline are outside this slice.

Review the isolated candidate. Resolve the independent use permission, target-action decision and mandatory obligations, the workload authentication seam, and Audit attribution and transaction behavior before authorizing a positive runtime path. An owner may retain process-local handles or commission durable state after reviewing those decisions. Neither option authorizes real credentials.
