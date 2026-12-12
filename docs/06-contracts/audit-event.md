# Security audit event and mandatory intent

## Internal dual-actor contract v1alpha2

Workload-mediated operations attribute an authenticated initiator and an independently
authenticated executor using separate typed fields. The organization is the storage partition.
An event can also carry its authoritative workspace ID. Legacy single-actor and unresolved
authentication events retain v1alpha1 and their original canonical bytes. The two actors must
have different principal IDs, an invariant enforced by domain and persistence code.

The v1alpha2 policy decision field identifies the requester's decision. The workload decision
is separately enforced and correlated through the request and correlation IDs. Storing both
decision references in the immutable event would require an approved digest and storage
revision. See the [versioned schema](../../schemas/platform/audit-event-v1alpha2.schema.json).

Status: Phase 1 draft; no audit store or integrity mechanism implemented.

## Contract and categories

[AuditEvent](../../schemas/platform/foundation.schema.json#/$defs/AuditEvent) records schemaVersion, unique auditEventId, enumerated eventType, timestamp, principal reference, explicit platform/organization/workspace/resource scope, action, optional resource/revision, outcome/reason, request/correlation, optional execution/decision IDs, classification and allowlisted redacted metadata. Unknown metadata fields are rejected. Application validation binds scope/resource/decision relationships and trusted timestamp; a client cannot submit a successful audit event as evidence of authorization.

`actorResolution: authenticated` requires a verified principal reference. Failed login with no resolved identity uses `actorResolution: unresolved`, no principal reference, eventType authentication and outcome denied/failed; it must not fabricate a user or treat attacker-supplied usernames as verified principal IDs. [Unresolved authentication fixture](../../examples/platform/AuditEvent-unresolved.json) is schema-tested. Other protected operations cannot use that exception.

Domain events describe owned state changes for projections; analytical events disclose authorized business facts to consumers; application logs aid debugging and may be best effort; security audit events are protected accountability evidence. These are not interchangeable queues or retention policies.

## Mandatory audited operations

Authentication/login/revocation/bootstrap/recovery; authorization denials; membership/group/role changes; policy edits/evaluations/publications; secret reference/resolution/rotation/revocation; resource publishing; discovery/sampling; query/tool/pipeline admission, completion and denial; AI context/data exposure; BI export; configuration import/export; extension install/disable/quarantine. Read-only audit queries and secret metadata access are themselves audited where disclosure is sensitive. Never persist raw prompts, samples, rows, SQL parameters, credentials or private keys in audit metadata.

## Atomicity and outages

Sensitive management mutation and required audit intent commit in the same PostgreSQL transaction through an explicit owned unit-of-work/outbox integration. Failure to durably persist mandatory intent rolls back the mutation. Dispatch/source/secret/exposure effects require durable intent before the effect, with terminal outcome appended afterward; a crash between effect and terminal event creates a reconcilable in-progress record, not silent success.

Audit transport outage after intent persistence may permit authorized effects only if approved durable-intent semantics and backlog limits are satisfied. If required storage is unavailable or capacity/ordering/integrity guarantees fail, deny new protected effects. Authentication attempts still deny on failure; successful login/bootstrap/token issuance cannot proceed without required durable evidence. No implicit unbounded local spool is allowed. A proposed encrypted bounded spool requires threat, persistence, crash, sequence, overflow and recovery tests before enablement; overflow fails closed, never drops mandatory records.

Append-only writer role differs from audit-reader, retention administrator and backup custodian. Track source-local sequence plus event ID, aggregate/version and occurrence/ingestion timestamps; do not claim global total order. Deduplicate event IDs idempotently and detect gaps. Hash chaining/signatures/WORM storage are candidate tamper-evidence mechanisms requiring key custody and malicious-operator threat validation; a hash field alone is not integrity assurance.

## Retention and recovery

Customer policy approves retention by classification/event type/jurisdiction and legal hold; no regulatory period is invented. Purge is separately authorized, audited and cannot silently break required integrity verification. Tenant filters and permitted metadata projection apply to every history/page/export. Recover undelivered intents in source sequence, verify integrity, deduplicate then reconcile unfinished effects. Restore rehearsals must include audit evidence and keys.

- **FR-AUDITINTENT-001:** No protected mutation or external disclosure/secret access proceeds without its required durable audit intent.
- **AC-AUDITINTENT-001:** Inject audit storage failure, transport failure, full backlog/spool, duplicate events, reordered delivery and crash after intent; assert fail-closed gates, idempotent recovery and no secret-bearing payload.

VAL-017 remains runtime validation pending. See [audit security](../08-security/audit-security.md), [Phase 1 persistence](../13-development/phase-01-persistence.md) and [positive fixture](../../examples/platform/AuditEvent.json).
