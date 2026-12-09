# Slice05.1 Tenant Context Resolver — isolated design and prerequisite assessment

Authorized owner: Identity/Governance application coordination (PIP input preparation),
FR-CONTEXT-001 and partial AC-CONTEXT-001/002. No PAP/PDP/PEP implementation or final Allow.
Starting HEAD/local origin tracking:90f1fdf; clean tree. Tracking is not a remote fetch.
Existing offline baseline177 passed; historical DB baseline106 passed is not rerun here.

## Prerequisites assessed before implementation

| Task / dependency | Assessment for this isolated P1-009 subset |
|---|---|
| P1-002 ports/composition | Existing owning ports/transaction isolation and architecture tests suffice. Production composition/approval is required before activation, non-blocking because only explicit isolated modes are added. |
| P1-004 Organization | Existing authoritative active-state/version reads suffice. Managed suspension/reactivation mutation semantics remain blocked and are not implemented; reading ineligible state denies. |
| P1-005 Workspace | Existing immutable ownership, active/archived state and workspace membership suffice. Sharing/resource settings enforcement is later policy work, not permission implied by context. |
| P1-006 Identity | Existing principal/session/credential-version model suffices for local human sessions. A narrow read-only session projection is essential and authorized; real OIDC/service authentication remains unsupported/denied. |
| P1-007 Membership | Independent active/revoked versioned memberships suffice. Groups/service-principal exceptions are out of scope and cannot produce supported contexts. |
| P1-008 Governance | Closed catalogue/exact-scope Role/Assignment models suffice. A reusable owning candidate-assembly facade avoids foreign repository access. Production delegation and general resource/platform administration are not enabled. |
| P1-013 authentication | Existing login establishes local sessions; context reads must not touch idle activity. Operator/OIDC/recovery/audit production prerequisites remain required before activation; no new login endpoint or credential issuance is introduced. |

P1-009 canonical dependencies P1-006/007/008 remain Partial, not relabeled Complete. The
essential extension is read-only verified session/fact acquisition; no new security model
or broad cross-context repository is justified. P1-010 is not started.

## Selected mechanics

- Human-user local-password sessions only; organization/workspace scopes only. Explicit
  platform requests deny pending a reviewed general platform facts facade. All other
  PrincipalType values, real OIDC and delegation deny, even though enums/contracts exist.
- Identity owns an ephemeral opaque input binding to bearer-derived evidence. The resolver
  receives no bearer/digest/verifier; arbitrary IDs, serialized AuthenticationContext and
  newly constructed input objects are not trusted. Each call verifies current persisted
  session/principal/credential-version state. The binding is not an authentication/context
  cache, serialized token, signature or security boundary against arbitrary trusted Python.
- One short REPEATABLE READ READ ONLY transaction reads Identity, owning scope/membership
  projections and Governance roles/assignments. No mutation locks, GUC authority, session
  activity writes, audit ledger writes, commits across contexts or external calls inside it.
- New read-only functions bind all scoped reads to the authenticated session principal.
  Selectors never supply principal/role/version assertions. Separate NOLOGIN owners receive
  only required SELECT columns; runtime receives EXECUTE only and no direct table grants.
  Owner-only read RLS policies are not runtime BYPASSRLS. No dynamic SQL or context table.
- Contexts are immutable internal values; canonical TenantContext mapping excludes internal
  versions/candidates/provenance/expiry. No contract field changes. Authentication session ID
  is canonical non-bearer metadata; token/digest/verifier never leaves Identity adapters.
- Isolated context lifetime candidate30 seconds, configurable1..60 seconds, capped by both
  session idle and absolute expiry. UTC-aware clock, exact expiry denies, no skew extension.
  TTL is not revocation: revalidation re-resolves all facts, compares the complete dependency
  evidence and rejects stale input with ConcurrencyConflict; callers discard and resolve anew.
- Snapshot-before-commit may immediately become stale. Revalidation after commit uses a new
  snapshot; no cache or claim of recall of already returned/committed effects. Code-owned
  permission catalogue identity is explicit, not an invented aggregate/version epoch.

## Audit and downstream boundary

Read-only context preparation is not final authorization or a protected mutation. No durable
audit implementation is introduced. Production authentication/authorization denials still
require the canonical audit boundary; this isolated resolver returns sanitized failures and
does not claim complete denied-request auditing or VAL-017 closure. Future PDP consumes the
resolved scoped candidate/freshness evidence; future PEP must independently enforce current
decisions and obligations at execution/delivery. Scope membership is not resource access.

## Capability privilege/dependency matrix — candidate s051_001, unapplied

| Function / NOLOGIN owner | SELECT dependencies | Nested EXECUTE and schema USAGE | Intended callers |
|---|---|---|---|
| identity.context_session(text) / eaag_s051_identity_read | principals: id/type/status/version; credentials: principal/version/revoked; sessions: binding, identity, audience, issuer, validity and revocation columns only; no verifier | identity USAGE; no helper/trigger/CHECK calls or writes | context runtime and organization read owner |
| organization.context_membership(text,text,text) / eaag_s051_organization_read | organizations: id/status/version; workspaces: organization/workspace ids/status/version; memberships: scoped ids/principal/status/version; owner-only SELECT RLS policies | identity.context_session EXECUTE; identity/organization USAGE | context runtime and governance read owner |
| governance.context_roles(text,text,text) / eaag_s051_governance_read | assignments: ids/scope/principal/status/version; roles: ids/scope/name/version; role_permissions: scoped role/permission ids; permissions: id/action/scope; owner-only SELECT policies on tenant tables | organization.context_membership EXECUTE; organization/governance USAGE | context runtime only |

All three are static SQL STABLE SECURITY DEFINER with search_path=pg_catalog and qualified
objects; PUBLIC execution is revoked. Runtime eaag_s051_context gets schema USAGE and these
three EXECUTEs, no table grants or owner-role membership. Owners receive CREATE temporarily
only inside the migration transaction to transfer function ownership, then lose it. Migrator
gets memberships only to transfer ownership; it is never context runtime. Session binding is
internal adapter material, never a context field or diagnostic. No write CHECK/trigger helpers
are needed: these functions only SELECT. A successful real resolver test is the positive
control for nested grants; negative privilege errors alone cannot establish correctness.

Provisioning refuses unknown baseline revisions, missing marker/wrong identities, conflicting
existing role/configuration, unsafe role attributes or memberships. Repeat provisioning does
not rotate existing credentials or rewrite earlier migrations. Owned-table hash/count
comparison is bounded evidence, not proof about arbitrary retained database objects. User
fixtures deliberately truncate named synthetic security tables, independently of provisioning.

## Complete supported fact set and failures

Human organization: current local session/principal/credential versions, active organization
and active organization membership, exact-scope assignments and referenced roles/catalogue.
Workspace additionally requires active owned workspace and independent active workspace
membership. Version evidence names each dependency separately; session revocation/idle state
has no invented version and is freshly checked. A genuinely empty applicable assignment set
is valid with zero candidates; missing provider results, dangling roles or bad catalogue facts
deny. Candidate timestamps/status/scope/principal/membership evidence must agree. Unexpected
provider exceptions become DependencyUnavailable without raw driver details. Missing/foreign
tenant membership and ineligible scopes share Scoped context unavailable, not existence data.

The immutable object is internally constructed and consumed inside trusted application code;
its Python type/fields are not a credential or proof of provenance. Never accept serialized
contexts as trusted input. Revalidation requires the opaque session binding and explicit same
selector, returns newly referenced unchanged evidence, and requires discard/re-resolve on
ConcurrencyConflict. Authentication failures, stale TTL and unavailable providers never
return the old object. Actor=effective subject; no authority to substitute another principal.

## Support and downstream readiness

Only canonical human-user with local password is supported. service-account,
external-application, mcp-client and runtime-identity have no supported verifier here and deny.
No positive delegation adapter exists; actor/subject/scope/validity/revocation/purpose/authority
constraints are future verification requirements, not implemented grants. Organization and
workspace contexts map to canonical TenantContext; platform/resource deny. Public schema and
OpenAPI are unchanged. Internal candidates/provenance/versions/expiry remain private.

For Slice05.2: stable canonical mapping and typed candidates are available, subject to pending
PostgreSQL validation. Only named snapshot schedules are assessed, not instantaneous global
revocation. Revalidation is required at future execution/delivery boundaries. Resource facts,
policy combining/restrictions, normalized decisions, typed obligations and enforcement remain
unimplemented. VAL-006 remains open. Slice05.2 needs a separate task and approval.
