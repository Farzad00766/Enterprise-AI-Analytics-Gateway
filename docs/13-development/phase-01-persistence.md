# Phase 1 conceptual persistence specification

Status: implementation-oriented logical design; physical DDL, migrations and unresolved lifecycle mechanics are not finalized.

## Ownership and records

| Context / proposed namespace | Records | Scope | Strong invariants |
|---|---|---|---|
| Organization Management / organization | organizations, workspaces, organization_memberships, workspace_memberships, groups/group_memberships | Organization roots; workspaces/groups/memberships scoped to organization | organizationId immutable; workspace belongs to one organization; membership key uniqueness |
| Identity Management / identity | principals, external_identity_bindings, local_credentials, sessions, service_accounts | Principal/provider bindings explicitly platform; service account belongs to organization | unique issuer+subject; secret material only approved credential provider; revoked sessions not reusable |
| Governance / governance | permissions, roles, role_assignments, policies, policy_revisions, sharing_grants, ownership bindings | Explicit platform/organization/workspace/resource scope | no accidental unscoped platform authority; role grant authority; pinned references and immutable owning scope |
| Secret Management / secrets | secret_bindings, secret_versions/leases metadata | Explicit scope and purpose | unique provider+secret+scope+version binding; no resolved secret bytes in generic metadata |
| Audit Management / audit | audit_intents, audit_events, delivery/integrity state | Explicit scope, protected append partitions | idempotent event ID; required intent before effect; append/read/retention duties separated |

These are proposed record names, not an unrestricted shared schema. Business contexts own repository ports and migrations. An identity binding can be platform-scoped while its memberships are organization-scoped; that does not make tenant analytical resources optional-scope records.

## Keys, references and versions

Use globally unique immutable opaque IDs plus composite unique keys where needed: `(organization_id,workspace_id)`, `(organization_id,principal_id)` membership and `(organization_id,workspace_id,principal_id)` workspace membership. Child records referencing workspaces use the composite organization/workspace FK, not workspaceId alone. Role/resource assignment scope must be consistent with authoritative ownership and current memberships; enforce compatible composite references where relationally expressible and application validation where cross-context contracts own relationships.

Cross-context FKs are explicit reviewed integrity references only; no cascading repository traversal or writes. Where an owner cannot expose a stable FK, use reference validation and reconciliation with restrictive deletion, not an unvalidated ID. Name uniqueness is domain/configuration-specific; do not make a display name an external identity key. Provider `(issuer,subject)` uniqueness is mandatory.

Mutable records have positive optimistic version and server-controlled created/updated timestamps. Immutable revision IDs differ from edit versions; Phase 1 does not impose publication/execution columns on memberships/sessions. Audit event timestamps distinguish occurrence from ingestion. Secrets/PII-sensitive fields require reviewed encryption/access choices.

## Transactions and destructive behavior

One owned mutation + required audit intent/outbox commits atomically. Initial administrator creation and role/membership invariants require an explicitly coordinated local application transaction; no external IdP/provider calls while holding long locks. Use compare-and-swap updates; assess READ COMMITTED versus stronger locking/serializable retries for last-admin, idempotency and bootstrap races in PoC. No default global SERIALIZABLE claim.

Organization/workspace suspension/archive/delete/purge and cross-workspace movement are proposed domain behaviors until reviewed. Deletion is restricted while dependencies/publications/jobs/recovery/retention exist; no cascade erases evidence or silently orphans resources. Session/token revocation, audit retention and tombstones have domain-specific rules. Recovery restores keys and authorization before admitting protected operations.

## PostgreSQL isolation and roles

Evaluate RLS on organization/workspace-scoped tables plus application authorization. Request/background roles must not own tables, be superuser or BYPASSRLS. Dedicated migration/owner role is offline/administrative, never a request/runtime connection. Audit append/read and secret metadata permissions are separate. FORCE ROW LEVEL SECURITY may be required for owner behavior but does not neutralize superuser/BYPASSRLS; verify actual roles.

Set verified scope transaction-locally after beginning the unit of work; absent/invalid scope denies. Avoid arbitrary user-controlled custom-GUC SQL or session-level context leakage. Pool checkout/return/rollback/cancellation must reset role/context and prepared state. Test same physical connection alternating tenants, exceptions, async cancellation, background workers and transaction reuse. Runtime worker identity supplies no tenant authority without a validated delegated context. Platform-scoped repository operations use explicit APIs/roles, not `organization_id IS NULL` bypass predicates.

## Migration and validation gates

Slice 02 adds an isolated Organization/Workspace physical candidate only; see
[report](phase-01-slice-02-report.md) and [test setup](../../infrastructure/database/testing/README.md).
No authoritative identity/membership/policy/audit schema is invented. Protected application
commit remains disabled; persistence-only synthetic commits are explicit. PostgreSQL role,
RLS, migration and pooling behavior remain unverified until real integration execution.
This does not approve proposed publication/revision/lifecycle mechanics under VAL-015.

Context-owned Alembic revision lineage, review ordering, forward-compatible expansion, destructive-change preflight and restore/rollback rehearsal. Physical schema design waits on VAL-006/013/015/016/017 decisions as applicable. POC-02/03/04/05/11 validate RLS, transaction races, SQLAlchemy unit-of-work/pooling, migrations and durable audit. No production migrations are created in Phase 0.1.
