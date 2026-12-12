# Phase 01 — Slice 07.2 — Audit attribution, Workspace scope and protected admission

## 1. Executive summary

Slice 07.2 resolves the remaining architectural blockers that prevented positive durable Secret
Broker composition. It introduces a **versioned dual-actor Audit representation** (`v1alpha2`)
without altering the frozen `v1alpha1` representation or its canonical bytes/digests, adds
**authoritative Workspace attribution** within the unchanged Organization partition, and wires
**integrity-aware protected admission** plus **fail-safe emergency revocation** into the isolated
broker. The candidate migration `s072_001` follows the applied `s064_001` head and is **not
executed**. All PostgreSQL capability tests are authored, not run.

The offline implementation is complete and self-consistent: **688 offline tests pass** (644
historical + 44 new), **209 PostgreSQL tests are discovered only**, and **897 unique identifiers**
are preserved and extended. No live database, Docker, dependency, provider or Git-publication
operation occurred.

**Disposition: partially implemented candidate, ready for architecture-owner review and controlled
migration review — not ready for controlled PostgreSQL validation until the migration is
separately authorized and the candidate SQL is reviewed.**

## 2. Approved owner decisions

| Decision | Implemented behavior | Status |
|---|---|---|
| SEC-OWNER-05 | `v1alpha2` `DualActorAuditEvent` with typed `AuditActor` (initiator/executor, authenticated), version-aware canonicalization and digest | Source complete, offline-tested; durable path unexecuted |
| SEC-OWNER-06 | `WorkspaceOwnership` port + `audit.workspace_owned` capability; Workspace events within their owning Organization; legacy path unchanged | Source complete, offline-tested; SQL unexecuted |
| SEC-OWNER-07 | `VersionedAuditAdmission.admit`/`terminal`; integrity status + versioned append coordinated under the Organization lock; `audit.protected_append_v2` | Source complete, offline-tested; SQL unexecuted |
| SEC-OWNER-08 | `revoke_failsafe` typed `RevocationOutcome`; privilege-reducing local transition that never depends on Audit success; bounded sanitized reconciliation | Source complete, offline-tested |

SEC-OWNER-01 through SEC-OWNER-04 and QF-07-001 remain honored and were not reopened.

## 3. Immediate baseline reconciliation

Published branch `main`, commit `13b7250c0320189fdebb45dae426c60f97d92441`, tree
`8e8c66732c5a09d8ed8decaadd7446e9cd6f43b1` were verified against `HEAD` and `HEAD^{tree}`.
The Git index is clean. The immediate
[Slice 07.1 final inventory](../slice-07-1-final-validation-inventory.json) was read as the
authoritative source manifest (SHA-256 `de1d2faef628b02ea54f38e31150d729e9a133826559de5ffd9ba96caf677edd`).
All 21 applied migration artifacts and all 190 historical/36 closeout evidence bindings are
preserved; the 847 immediate-baseline identifiers remain (604 historical offline, 24 Slice 07
offline, 16 Slice 07.1 offline, 199 historical PostgreSQL, four Slice 07.1 PostgreSQL candidates).

[Slice 07.2 validation inventory](../slice-07-2-validation-inventory.json) records source
fingerprints and explicit old-to-new mappings for every changed source file.

## 4. Authoritative requirements

FR-AUDITINTENT-001 (durable pre-effect intent), FR-SECRET-001/AC-SECRET-001 (scoped purpose/
audience/expiry/outage), FR-CONTEXT-001 (trusted tenant facts), SEC-TENANT-001, SEC-AUDIT-001,
ADR-020 (central policy), ADR-024 (unified extension framework boundary), ADR-048 (trust
framework), ADR-060 (local transaction participants), VAL-006/009/013/016/017, AUD-ACCEPT-01 and
INT-R03 were reconciled against the actual domain, application, persistence, SQL and worker source.
No canonical wire schema, OpenAPI or example was changed for `v1alpha1`; the new representation is
additive.

## 5. Audit contract evolution

- `v1alpha1` (`AuditEvent`) is byte-for-byte frozen: canonical bytes, digest and reconstruction are
  unchanged.
- `v1alpha2` (`DualActorAuditEvent`) adds closed typed actor references (`ActorRole`,
  `AuditActor`), exact scope, and deterministic `canonical_bytes_v2`/`compute_digest_v2`.
- `VersionedAuditEvent = AuditEvent | DualActorAuditEvent`; `versioned_compute_digest` dispatches
  and returns exactly `compute_digest` for `v1alpha1`.
- Unsupported versions fail closed as `UNSUPPORTED_REPRESENTATION`, never corruption.

## 6. Actor role semantics

Dual-actor attribution is reserved for operations whose real semantics include both actors
(workload-mediated human operations). Direct human and independently initiated single-actor
operations continue to use `v1alpha1`. Both dual actors are authenticated and distinct; unresolved
actors remain confined to the historical single-actor authentication-failure exception. No actor
is fabricated, and no correlation/execution/decision/resource field is overloaded as a second actor.

## 7. Version compatibility

Version negotiation is by the explicit `schema_version` discriminator. Reconstruction accepts both
the legacy 25-column projection and the post-migration 29-column projection, preserving exact
historical digests while never downgrading a Workspace event to Organization or backfilling actors.

## 8. Canonicalization and digest preservation

`canonical_bytes(event)` for `v1alpha1` is unchanged; offline tests assert the historical digest is
equal before and after the new implementation. Changing either actor or the Workspace attribution
changes the new digest (tested).

## 9. Mixed-version chain behavior

One Organization chain accepts `v1alpha1`/`v1alpha2` in any supported order; `chain_record` links
predecessor digests across versions. Organization and Workspace events share the Organization
chain; no separate Workspace chain is introduced.

## 10. Workspace ownership and scope

`WorkspaceOwnership.verify(organization, workspace)` is the authoritative fact. The offline
`MemoryAuditStore` enrolls ownership; the candidate `audit.workspace_owned(p_org,p_ws)` reads
`organization.workspaces` as SECURITY DEFINER (offline migrator owner) and exposes only the exact
pair. Caller-supplied ownership is never trusted; unknown/foreign/missing Workspaces are rejected.

## 11. Audit append evolution

`PostgresAuditStore.append_versioned_intent` dispatches: `v1alpha1` reuses the historical
organization-only path (workspace rejected); `v1alpha2` uses `audit.append_event_v2` with Workspace
ownership verification and dual-actor persistence, atomically with the outbox obligation. The
legacy rejection boundary is preserved (tested).

## 12. Reconstruction and delivery compatibility

`decode_persisted_record` is version-aware. The legacy pending/delivery path remains
organization-only and fails closed on Workspace records (`Unsupported audit pending delivery
scope`), never downgrading or misclassifying them as corruption.

## 13. Integrity-aware admission

`VersionedAuditAdmission.admit` establishes integrity status and appends/confirms the pre-effect
intent under the Organization synchronization boundary. `BLOCKED` (a known durable
`audit.integrity_blocks` row) denies; missing/unavailable status denies. `terminal` records
post-effect outcomes and remains recordable in a blocked Organization. Absence of a block is never
described as full chain verification.

## 14. Emergency revocation

`revoke_failsafe` resolves trusted revocation authority first (authority outage is not bypassed),
applies the irreversible local `ACTIVE → REVOKED` transition, then attempts durable recording. A
typed `RevocationOutcome` distinguishes audited, unaudited, already-inactive, unknown, denied,
authority-unavailable and lost-to-consumption. A bounded sanitized reconciliation buffer records
unrecorded revocations; exhaustion never blocks the protective transition.

## 15. Reconciliation limitations

Reconciliation is process-local, bounded, sanitized (correlation, scope, timestamps, failure
category only), and is lost on restart. It does not fabricate durable evidence and is not a
production emergency journal.

## 16. Secret Broker integration

The isolated broker composes real requester context resolution, independent synthetic workload
authority, real Central Policy Engine decisions for two subjects, typed PEP, the process-local
broker, synthetic provider, and versioned dual-actor Audit admission. The offline positive path
records canonical `v1alpha2` events with initiator=requester and executor=workload at exact
Workspace scope, confirmed by independent readback.

## 17. Migration design

`s072_001` (down_revision `s064_001`) adds four nullable actor columns with consistency constraints,
`audit.workspace_owned`, `audit.integrity_status`, `audit.append_event_v2` and
`audit.protected_append_v2`. No historical row, outbox, claim-history, integrity-block, sequence or
ownership row is rewritten; the whole-row projection of `audit.events` changes only by the four
nullable columns. See [migration design](slice-07-2-migration.md).

## 18. Database privilege delta

The writer temporarily holds schema CREATE inside the migration transaction (SET LOCAL ROLE), and
`audit.workspace_owned` is owned by the offline migrator and granted EXECUTE only to the writer.
Runtime roles gain no direct table access, no PUBLIC execution, no owner membership, no BYPASSRLS,
no dispatcher credential. The complete delta is in the migration document.

## 19. Security threat model

The [threat delta](slice-07-2-secret-threat-delta.md) covers fabricated actor, confused deputy,
cross-tenant Workspace attribution, stale integrity reads, block/admission races, revocation during
outage, and false durable-evidence claims, each with controls, verification status and residual
risk. PostgreSQL tests remain unexecuted and are not claimed as verified mitigations.

## 20. Concurrency boundaries

Admission linearizes at the Organization advisory lock (6061) shared with the integrity latch and
append; a block that wins before admission denies, and an already-committed intent is not
retroactively undone. The provider call holds no database transaction and no lifecycle lock.
No distributed fencing or external-effect recall is claimed.

## 21. Offline validation

Executed offline **688/688 pass**, zero failures/errors/skips. Overlapping suites are not additive:
644 historical+Slice 07/07.1 offline, 44 new Slice 07.2 offline (versioning, reconstruction v2,
admission, revocation). Architecture import boundaries: 100 modules, zero violations. Candidate
lint, format and mypy (132 source files) pass. Foundation (JSON Schema + OpenAPI) passes with zero
errors/warnings: [results](../slice-07-2-foundation-results.json).

## 22. Candidate PostgreSQL tests

Six new owner-only candidate tests in `tests/integration/secrets/` cover versioned
Organization/Workspace append, dual-actor readback, digest, mixed-version chain, conflicting
duplicate idempotency, ownership/privilege rejection and Workspace-ownership narrowness. All 209
PostgreSQL tests (199 historical + 4 Slice 07.1 + 6 Slice 07.2) are discovered, **not executed**.

## 23. Historical preservation strategy

All 21 applied migrations, all historical evidence/closeout bindings and all 847 immediate-baseline
identifiers are preserved. Historical `v1alpha1` events keep exact columns, payload and digests.
Preservation is endpoint equality between independent captures; no continuous-preservation claim
is made.

## 24. Controlled owner handoff

The [handoff](slice-07-2-postgresql-handoff.md) is a staged owner-operated workflow (review →
read-only preflight → independent verify → controlled migration → verify → ledger no-op → focused
attribution → focused secret → audit/policy regression → full PostgreSQL → combined → capture →
final ledger no-op → final verify → preservation → closeout). Each stage requires explicit
authorization and reviewed predecessor evidence; no automatic progression.

## 25. Remaining blockers

INT-R03 (production database trust boundary) remains unresolved. Durable dual-actor/Workspace
recording, migration execution, cross-connection visibility, and live revocation reconciliation
require user-operated PostgreSQL evidence. No unrelated VAL issue is closed.

## 26. Production prerequisites

VAL-013 (secret storage/key custody), VAL-017 (durable audit), VAL-006 (policy), VAL-016
(authentication/bootstrap) and resolution of INT-R03 remain open. Production workload identity,
provider security, recovery and emergency reconciliation are separately validated.

## 27. Acceptance recommendation

**Partially implemented — ready for architecture-owner review and controlled migration review.**
A successful offline implementation does not prove migration execution, durable dual-actor
recording, Workspace attribution, cross-connection visibility or production security. Do not
advance to controlled PostgreSQL validation until the candidate migration and privilege delta are
separately authorized and reviewed.

Retain P1-011 Partial, P1-012 Partial, VAL-013 Open, VAL-017 Open, INT-R03 unresolved for
production, Gate A Blocked, Production Runtime Disabled. No Slice 07.3 or later work is started.
