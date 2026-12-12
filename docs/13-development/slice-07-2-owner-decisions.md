# Slice 07.2 owner decisions — design reconciliation

SEC-OWNER-05 through SEC-OWNER-08 were approved by the architecture owner. This document records
the design reconciliation performed before implementation: existing contract, exact blocker,
approved direction, implementation, affected contexts, database/privilege changes, compatibility,
concurrency, security tests and remaining limitations. No new ADR is required; the directions are
compatible internal refinements of the accepted Audit Foundation and Secret Management ownership.
No unresolved implementation-level decision is marked Accepted on the owner's behalf.

## SEC-OWNER-05 — Versioned dual-actor Audit contract

- **Existing contract:** `AuditEvent` (`v1alpha1`) with one `principal` + `actor_resolution`.
- **Blocker:** no representation for independently identifiable initiating and executing actors.
- **Direction:** additive versioned representation; preserve `v1alpha1` bytes/digests.
- **Implementation:** `SCHEMA_VERSION_V2`, `ActorRole`, `AuditActor`, `DualActorAuditEvent`,
  `canonical_bytes_v2`, `compute_digest_v2`, version-aware reconstruction.
- **Contexts:** Audit Management domain + persistence; consumed by Secret Management ports.
- **DB change:** four nullable actor columns (candidate `s072_001`).
- **Privilege change:** none for runtime; writer-owned append capability.
- **Compatibility:** `v1alpha1` frozen; no event conversion or actor backfill.
- **Concurrency:** no new lock; append shares the Organization lock.
- **Security tests:** `tests/audit/test_audit_versioning.py`, `test_audit_reconstruction_v2.py`.
- **Limitations:** durable dual-actor storage unexecuted.

## SEC-OWNER-06 — Authoritative Workspace Audit scope

- **Existing contract:** Organization is the Audit partition; `audit.events.workspace_id` exists
  but append rejects Workspace.
- **Blocker:** no authoritative Organization+Workspace ownership verification for attribution.
- **Direction:** explicit Workspace attribution within the owning Organization.
- **Implementation:** `WorkspaceOwnership` port; `audit.workspace_owned` capability; versioned append.
- **Contexts:** Audit Management (ownership port), Organization/Workspace ownership source.
- **DB change:** `audit.workspace_owned(text,text)`.
- **Privilege change:** migrator-owned, EXECUTE to writer only.
- **Compatibility:** legacy organization-only append and its rejection tests unchanged.
- **Concurrency:** ownership read under the Organization lock at append.
- **Security tests:** versioning/workspace/reconstruction tests; PG candidates.
- **Limitations:** SQL ownership verification unexecuted; delivery of Workspace events still fails closed.

## SEC-OWNER-07 — Integrity-aware protected admission

- **Existing contract:** `audit.integrity_blocks` latch restricts delivery only.
- **Blocker:** no protected-operation admission semantics.
- **Direction:** deny new protected Secret operations on a known block/unavailable status.
- **Implementation:** `VersionedAuditAdmission.admit/terminal`; `audit.integrity_status`;
  `audit.protected_append_v2` (status + append under the Organization lock).
- **Contexts:** Audit Management (admission), Secret Management (broker consumption).
- **DB change:** `audit.integrity_status`, `audit.protected_append_v2`.
- **Privilege change:** EXECUTE to the append runtime and dispatch; no Secret Management grants.
- **Compatibility:** existing delivery integrity gate unchanged.
- **Concurrency:** linearization at advisory lock 6061; provider call outside any DB transaction.
- **Security tests:** `tests/secrets/test_secret_admission.py`; PG candidates.
- **Limitations:** live race/block coordination unexecuted; absence of a block is not chain proof.

## SEC-OWNER-08 — Fail-safe security revocation

- **Existing contract:** broker revocation depends on durable Audit admission.
- **Blocker:** a protective local revocation cannot proceed during Audit outage.
- **Direction:** privilege-reducing local revocation independent of Audit success.
- **Implementation:** `revoke_failsafe`, `RevocationOutcome`, bounded sanitized reconciliation.
- **Contexts:** Secret Management (broker lifecycle).
- **DB change:** none.
- **Privilege change:** none; no issue/renew/redeem path added.
- **Compatibility:** normal audited `revoke` unchanged.
- **Concurrency:** local lifecycle lock; first ACTIVE→REVOKED transition wins.
- **Security tests:** `tests/secrets/test_secret_admission.py`; PG candidates.
- **Limitations:** reconciliation is process-local and lost on restart.

## Traceability

| Decision | Requirement | Contracts | Source | Tests | Limitation |
|---|---|---|---|---|---|
| SEC-OWNER-05 | FR-AUDITINTENT-001, SEC-AUDIT-001 | audit-event.md, ADR-048 | `eaag_domain/audit`, `audit_reconstruction.py`, `s072_001` | versioning + reconstruction | durable path unexecuted |
| SEC-OWNER-06 | SEC-TENANT-001, FR-CONTEXT-001 | platform-foundation.md | `audit.py`, `audit_reconstruction.py`, `s072_001` | workspace + reconstruction | SQL ownership unexecuted |
| SEC-OWNER-07 | SEC-AUDIT-001, VAL-017 | audit-event.md, ADR-060 | secrets service/ports, `s072_001` | admission tests | live race unexecuted |
| SEC-OWNER-08 | FR-SECRET-001, AC-SECRET-001 | secret-management.md | secrets service | admission revocation tests | local-only reconciliation |

[Validation inventory](../slice-07-2-validation-inventory.json) records source fingerprints and
old-to-new mappings for every changed source file.
