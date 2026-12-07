# Platform Foundation domain and identity contracts

Status: Phase 1 draft; structurally testable contracts, no domain or authentication implementation.

## Contract ownership and representation

[Reusable definitions](../../schemas/platform/foundation.schema.json) group wire value types for review, not aggregates into a shared database model. Definition IDs are JSON Pointer fragments. Organization Management owns Organization, Workspace and memberships; Identity Management owns principals, authentication and service accounts; Governance owns roles, permissions, assignments, sharing and ownership authorization; Secret Management owns reference/handle metadata; Audit Management owns audit evidence. Each uses its own repository/application facade.

### Organization aggregate

OrganizationId is globally unique within a deployment and immutable. Creation requires platform `organization.create`, a unique ID, an existing active accountable owner and a valid initial administrator assignment. Name uniqueness is scoped to deployment if configured, not an identifier substitute. OrganizationSettings contains explicit business timezone/locale and optional policy references. Timezone names require IANA validation beyond JSON Schema. One organization owns each organization-scoped resource. OrganizationPolicyBinding references a Governance-owned revision; no mutable policy object is embedded.

OrganizationMembership is an independently versioned membership record under the Organization Management boundary; large membership sets are not loaded with the Organization aggregate. Commands validate organization/principal existence and grant authority. The bootstrap transaction must atomically create the first authorized administrator binding; normal membership editing cannot self-elevate. Removing the last effective organization administrator must be rejected or invoke an explicitly approved recovery flow.

Suspension blocks new protected work and rechecks in-flight delivery through Governance. Suspension is not deletion. Proposed deletion semantics: require dependency inventory, legal/retention disposition, revoked sessions/jobs and no active publications; tombstone identity rather than orphan foreign references. Recovery after suspension requires explicit authorized reactivation and audit. Retention and irreversible purge mechanics remain VAL-015/014/017 decisions; no organization-delete API is enabled by these drafts.

### Workspace aggregate

Workspace belongs to exactly one immutable OrganizationId. Creator must have workspace-create authority in an active organization. Settings cannot relax mandatory organization/platform restrictions; omitted timezone inherits the authoritative organization setting. WorkspaceMembership requires an active organization membership unless an explicitly approved service-principal grant model is adopted. Adding/removing members updates authoritative versions and invalidates authorization caches; it does not transfer resource ownership.

WorkspaceResourceBinding identifies an owner-scoped resource; shared organization resources use explicit SharingGrant and pinned revision references. No uncontrolled copy or cross-organization reference is allowed. Proposed archive removes new authoring/execution availability while retaining evidence; delete requires dependency/retention review. Cross-workspace movement requires source/target authority, dependency closure and new policy checks and is not enabled in Phase 1. Cross-organization moves are prohibited absent an approved future architecture direction.

### Identity and authorization concepts

PrincipalId is a deployment-owned opaque ID. PrincipalType is human-user, service-account, external-application, mcp-client or runtime-identity. A protocol name is not a trusted type assertion. Map external `(issuer, subject)` to a local principal using an authoritative unique binding; email/display name is not a stable join key. AuthenticatedIdentity proves authentication only. External groups/roles become trusted attributes only through explicit allowlisted mapping, never automatic administrator rights.

AuthenticationContext binds issuer, subject, session, authentication methods/strength and expiry. ServiceAccount has scoped ownership and CredentialReference, not returned credential values. GroupMembership and RoleAssignment are independently versioned. Permission is a server-owned action/scope catalogue entry; clients cannot register arbitrary permissions. Role permission sets must stay within the assigner's grant authority. A RoleAssignment's scope must be compatible with the role and principal membership. Revocation increments authoritative versions; stale snapshots cannot indefinitely authorize work.

## Resource ownership, visibility and sharing

ResourceOwnership records identity/kind, organization, optional workspace, owner/creator principal references, timestamps, optional immutable revision, scope and sharing grant IDs. Organization scope forbids a workspaceId; workspace scope requires one. PlatformResourceOwnership is a separate explicit contract, never an omitted organization interpreted as platform authority. The portable legacy resource envelope is not a replacement for this internal ownership contract; metadata.ownerId must resolve to a verified principal reference.

PlatformContext separately represents authenticated platform management authority; it cannot be substituted for an organization/workspace TenantContext. RoleAssignment has explicit active/revoked status plus optimistic version; removal must invalidate authoritative authorization, not merely hide a UI row.

Owner is accountable, creator is historical, visibility permits discovery, authorization permits an action, publication binds a revision and consumer access adds delivery constraints. None implies the others. SharingGrant stays within one organization, references an immutable revision and grants only listed actions subject to current source/output policy. Owner departure requires reassignment or unavailable-resource handling, not automatic ownership by the last editor.

## Application ports, repositories and events

| Owner | Application ports | Repositories | Invariants/events |
|---|---|---|---|
| Organization Management | createOrganization, configureOrganization, createWorkspace, add/revokeMembership | OrganizationRepository, WorkspaceRepository, OrganizationMembershipRepository, WorkspaceMembershipRepository | Immutable scope, last-admin protection; OrganizationCreated, WorkspaceCreated, MembershipChanged, OrganizationSuspended |
| Identity Management | mapExternalIdentity, authenticate, disablePrincipal, manageServiceAccount | PrincipalRepository, ExternalIdentityBindingRepository, SessionRepository, ServiceAccountRepository | Issuer/subject uniqueness, no default admin; PrincipalDisabled, SessionRevoked |
| Governance | assign/revokeRole, evaluateDecision, grant/revokeSharing, validateOwnership | RoleRepository, AssignmentRepository, PolicyRepository, SharingGrantRepository | No self-escalation, deny precedence; RoleAssignmentChanged, PolicyChanged, SharingRevoked |
| Secret Management | createReference, resolveCapability, rotate/revokeBinding | SecretBindingRepository | Scope/purpose/audience/expiry, no plaintext; SecretBindingRevoked |
| Audit Management | appendIntent, appendEvent, queryAuthorizedHistory | AuditIntentRepository, AuditPartitionRepository | Append access separate from read/retention administration; AuditGapDetected |

One owned aggregate/record version plus mandatory audit intent commits atomically. Cross-context references use IDs and application validation; no aggregate imports another context repository. Role/membership changes and initial administrator binding require an explicitly coordinated local application transaction and security review. No external IdP/secret-provider round trip runs inside a long database transaction. Projections may be eventual but authoritative authorization cannot depend solely on them.

## Stable Phase 1 requirements and acceptance

- **FR-FOUNDATION-001:** Organization/workspace creation assigns exactly one immutable verified owning scope and rejects missing/foreign membership and references.
- **FR-FOUNDATION-002:** Role assignment cannot exceed assigner's allowed grant authority or weaken organization mandatory restrictions.
- **FR-FOUNDATION-003:** Explicit platform ownership is required for platform resources; missing tenant metadata never elevates a resource to platform scope.
- **AC-FOUNDATION-001:** Two organization fixtures with duplicate display names but distinct IDs remain isolated; foreign workspace/member/role references produce no mutation and sanitized denial.
- **AC-FOUNDATION-002:** A concurrent membership edit produces one committed version and a conflict; revocation blocks subsequent protected actions without relying on cache expiry alone.
- **AC-FOUNDATION-003:** Suspend/archive/delete/move requests cannot silently orphan dependencies or erase retained audit; destructive operations stay unavailable until reviewed.

## Failure semantics and readiness

Missing authentication yields 401; missing scope/malformed ownership is validation failure; hidden foreign resource is non-disclosing 404; stale optimistic version/idempotency conflict yields 409; missing policy/audit guarantees yields 503 and no protected effect. Schema-valid foreign references still require semantic rejection. See [tenant context](tenant-context.md), [persistence](../13-development/phase-01-persistence.md), [policy](policy-dsl.md) and [Phase 1 gates](../13-development/readiness-gates.md). Local identity, secret provider and audit implementation remain critical validation dependencies, not completed features.
