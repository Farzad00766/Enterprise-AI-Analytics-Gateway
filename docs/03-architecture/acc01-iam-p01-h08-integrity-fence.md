# H08: Audit integrity write-conflict fence

Status: Owner-authorized bounded design; 008 source authored, not executed or accepted.
Gate A BLOCKED; Production DISABLED.

## Ownership and scope

Audit owns the per-organization `audit.iam_p01_integrity_fences` relation and its
private write participant. This is a local PostgreSQL transaction participant under
[ADR-060](../adr/ADR-060-local-security-transaction-participants.md), not a new
application API, execution service, cross-context repository or source-write port.
Requirements are H08-SRC-001/002 and the existing IAM-P01 authorization boundary.
H08-SRC-003/004 are separate exact constraint-helper grants in the same successor.

The Owner explicitly approved an additive integrity-block trigger and an Audit-owned
MVCC fence. That approval does not constitute behavioral validation or production
authorization. Frozen 006/007 SQL and historical integrity helper bodies remain unchanged.

## Why advisory locking is insufficient

A SERIALIZABLE transaction can establish its snapshot before another transaction
commits an integrity block. Waiting for the existing organization advisory lock
does not refresh that snapshot. Reading the block table after waiting can therefore
observe the earlier clear state. Neither an advisory lock alone nor an assumption
about SSI detection establishes the required fail-closed behavior.

## Transaction protocol

Both participants acquire the existing organization advisory lock using key seed
6061 and upsert the same organization's fence row, incrementing its generation.
The fence is not a cache of block state.

- SERIALIZABLE scoped append invokes the new private Audit integrity participant,
  touches the fence, then checks the authoritative block relation.
- Historical READ COMMITTED block insertion retains its existing public capability
  contract. A BEFORE INSERT/UPDATE/DELETE trigger touches the fence in that same
  transaction. Changes to a block's organization key are rejected.
- Existing blocks are seeded during the successor transaction.
- Generation overflow fails the transaction; no wraparound or reset is authorized.

If a fence version was committed after the append transaction's snapshot, the
conflicting upsert must fail with SQLSTATE `40001`. If append acquires the lock
first, the blocker waits until append commits or rolls back. A fresh complete
transaction sees the committed block and is denied with `42501`.

No retry is performed within the failed transaction. Fence, business mutation,
Audit event and outbox changes share the caller's commit/rollback boundary.

## Capability boundary

The NOLOGIN Audit delivery role owns the FORCE-RLS fence and private functions.
Only the existing Audit writer receives EXECUTE on the SERIALIZABLE status
participant. Product logins receive neither raw fence privileges nor direct
EXECUTE on any new private participant. Scope must match the selected organization.
The existing workspace ownership projection replaces the writer's raw workspace
read; it does not add a workspace table grant.

Creation-time schema privileges are revoked before completion. Readiness must
reject unexpected private ACLs, owner privilege escalation, memberships, helper
overloads, missing RLS or body drift. Catalog inspection is not behavioral proof.

## Required Owner validation

Run fresh installation through 008, actual 007-to-008 upgrade, and the historical
006-to-007-to-008 chain on separate positively verified new isolated targets.
Exercise both concurrency orders, stale-snapshot `40001`, fresh-transaction block
denial, historical READ COMMITTED behavior, atomic rollback, workspace/tenant
denials and direct private-capability denials. Independently review installed
Audit bodies before effectful regressions. Preserve evidence; never retry against
retained historical targets or automatically clean up.

Source inventory, the Owner workflow and execution limitations are tracked in the
[008 handoff](../13-development/acc01-iam-p01-h08-008-handoff.md).
