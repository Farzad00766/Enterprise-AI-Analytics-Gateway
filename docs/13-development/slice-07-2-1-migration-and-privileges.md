# Slice 07.2.1 migration and privilege review

`s072_001` remains the only candidate revision, after `s064_001`. The two versioned append
capabilities have 27 PostgreSQL identity arguments. Static tests resolve aliases and ignore
type modifiers when comparing definitions, ACL signatures, and nested parameter forwarding.
The owner must still verify catalog resolution and actual execution in PostgreSQL 17.

| Principal or object | Applied s064_001 | Candidate s072_001 |
|---|---|---|
| Append login `eaag_s06_audit` | Schema USAGE, scoped legacy append and chain-head execution | Same plus versioned protected append, versioned terminal append and the scoped final integrity status wrapper. No direct table or column grant. |
| Reader login `eaag_s06_read` | Schema USAGE and scoped read/count capabilities | Existing capabilities reconstruct either immutable version. No new EXECUTE or direct table grant. |
| Dispatch login `eaag_s06_dispatch` | Scoped integrity lock, history, block, claim, readiness, lease recovery and transition | Existing privileges unchanged. Audit's reviewed worker validates and delivers both event versions within the same organization partition. |
| Writer capability owner | Existing scoped Audit event/outbox privileges | Owns both versioned append functions and the status wrapper. Gains EXECUTE on the Workspace fact and existing integrity lock. Gains no table privilege on the block table or Workspace. |
| Reader capability owner | Existing scoped Audit reads | Owns the Workspace fact. Gains Organization schema USAGE, SELECT on just `organization_id` and `workspace_id`, and the matching FORCE RLS SELECT predicate. The predicate matches the existing organization GUC. No appender, reader or dispatcher login becomes a member. |
| Delivery capability owner | Integrity table SELECT and INSERT subject to FORCE RLS. Inserts must refer to the exact event, organization and sequence. | Same. Existing `audit.integrity_lock` remains owned here. It validates scope, enforces READ COMMITTED, and acquires advisory transaction lock 6061 before reading. Writer reaches the latch only through this capability. |
| Organization owner | Owns the Workspace table and its FORCE RLS policies | Creates the scoped projection grant and policy. Existing read, insert, update policies remain. |
| Migrator | Existing offline schema and verification access | Uses transaction-bounded schema CREATE for the writer/reader definitions. The harness requires three explicit, temporary SET-only memberships for Audit owner roles, with separately verified revocation. No new permanent membership. |
| PUBLIC | No relevant direct access or EXECUTE | Explicitly revoked for the four new functions. |
| `audit.events` | Legacy immutable event columns and digest | Four nullable attribution columns, identifier constraint, and version/actor constraint. Existing values and digests are retained. Historical actor fields must be NULL. |

Every new SECURITY DEFINER fixes its search path to `pg_catalog` and uses qualified capabilities.
The versioned append validates the Workspace after acquiring lock 6061. Protected append calls
the status wrapper under the same connection/transaction, then inserts event and outbox atomically.
The final status query uses a separate short transaction. No transaction spans a provider call.
An empty result from the reviewed protected function denotes a known block. Unexpected or unconfirmed
database results deny use. Terminal append remains available for incident evidence.

The verifier compares the exact allowed catalog delta and new function bodies. The old schema
security digest and new digest are separately recorded. Row preservation uses the old-column
`audit.events` projection and explicit historical actor NULL assertions. No inherited privilege or
owner fallback is treated as security evidence. INT-R03 remains unresolved for production.
