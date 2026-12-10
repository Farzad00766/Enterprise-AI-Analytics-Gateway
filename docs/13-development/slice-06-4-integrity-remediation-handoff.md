# Slice 06.4 integrity investigation handoff

**AUD-INTEGRITY-002 — OPEN.** This note records an outstanding finding for separate
architecture-owner review. Slice 06.4 has not started. [Slice 06.3 closeout](phase-01-slice-06-3-closeout-report.md)

`PostgresAuditStore.pending()` reads the scoped batch, then eagerly materializes the batch
with `_record()`. Invalid persisted content or a mismatched digest can raise during
construction. `AuditRecord` validates the digest before an entry is returned. In
`DeliveryWorker.run()`, the per-entry verifier and quarantine path are reachable only after
`pending()` returns. Reconstruction failure can therefore abort delivery for healthy entries
in the same batch. This is a fail-closed reconstruction path with a batch availability and
durable-quarantine gap. [Batch read](../../packages/persistence/src/eaag_persistence/audit.py#L175) ·
[Record reconstruction](../../packages/persistence/src/eaag_persistence/audit.py#L258) ·
[Digest check](../../packages/domain/src/eaag_domain/audit/__init__.py#L256) ·
[Worker](../../packages/application/src/eaag_application/audit/service.py#L103)

Existing focused offline diagnostics show that a corrupt digest raises during reconstruction
and the worker reaches neither send nor quarantine. Their IDs were retained in the successful
user recovery offline suite. The evidence demonstrates the application and persistence
failure path under a synthetic corrupted record. It leaves the live PostgreSQL behavior of
any future isolation design open. [Diagnostics](../../tests/audit/test_audit_lease_hardening.py#L257) ·
[Offline execution](../slice-06-3-user-rec01-offline.json)

## Questions for a separately authorized review

- Which owned boundary can identify a corrupt row from minimal trusted identifiers while
  enforcing organization scope, least privilege and non-disclosure?
- How should the system keep immutable evidence and record an accountable disposition for
  unreadable rows while preserving healthy-row progress, ordering and outbox obligations?
- Which states and races need proof against existing lease fencing, recovery, capacity,
  unauthorized authority and restart behavior?
- What should qualify as a bounded corruption fixture and independent PostgreSQL evidence
  for valid-row continuation, durable isolation, observability and preserved record bytes?

The application port and persistence contract for corrupt acquisition, disposition authority,
maintenance or retention policy, and any storage or migration implications remain undecided.
VAL-017 remains Open. [Audit intent contract](../06-contracts/audit-event.md) ·
[Validation register](open-issues-and-validation.md)
