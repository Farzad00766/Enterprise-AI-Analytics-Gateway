# ACC-01-ORG — Enterprise Organization and Hierarchical Workspace Architecture

Status: **ACC-01-ORG-H01-R08_PENDING_OWNER_READ_ONLY_DIAGNOSTICS** for the
bounded ACC-01-ORG/H01 scope. This document records the seven Owner-approved
architecture decisions as accepted direction and distinguishes accepted decision
semantics from proposed implementation mechanics and Owner validation still
required. H01 is a bounded functional-completeness correction recorded in
section 6; it does not reopen those seven decisions, grant Owner acceptance,
start ACC-02, or change Gate A / Production restrictions.

Baseline reviewed: published ACC-01 commit
`204aecbc3e456e1549783e45c66d5458bd257ba1`. Existing unpublished ACC-01-UI /
H01 / H02 / H02-R01 / H02-R02 / H03 / H03-R01 working-tree source is preserved.
Historical accepted manifests and evidence are not rewritten.

## 1. Baseline assessment and gap matrix

The existing implementation already provides Organizations, flat Workspaces,
exact-scope RBAC candidates, independent memberships, mandatory canonical Audit,
operator-approved initial administration, optimistic concurrency and additive
Memory/PostgreSQL management ports. ACC-01-ORG extends those contracts rather
than creating a parallel organizational model.

| Capability | Existing location | Required target behavior | Identified gap | Proposed implementation | Security impact | Migration impact | Validation requirement |
|---|---|---|---|---|---|---|---|
| Multi-Organization tenancy | `Organization`, `OrganizationRepository`, exact-scope membership/Policy | Every Organization is an independent tenant, including single-Organization installs | Already implemented; preserve | No single-tenant mode or bypass added | Maintains tenant isolation | None | Existing and cross-Organization denial regressions |
| Flat Workspace ownership | `Workspace`, ManagementStore, SQL workspaces | Independent stored lifecycle; existing rows remain valid root workspaces | No parent link, path, ancestor resolution or bounded hierarchy | Pure hierarchy resolver; nullable immutable `parent_workspace_id`; same-Organization FK; depth/cycle trigger; lazy explorer APIs | Prevents cross-Organization parents, cycles, self-parenting and over-depth traversal | Additive nullable column + composite FK/trigger; existing rows become roots | Domain, Memory, SQL source, HTTP and durable journey checks |
| Workspace lifecycle | Stored `active`/`suspended`; org suspension check in API | Effective operational state derived from Organization + all ancestors; stored state independent | No effective status or safe blocking reason; suspended workspace recovery projection was incomplete | Pure `effective_workspace_lifecycle*`; projections expose stored status, effective status and safe reason; management planning/recovery and SQL execution enforce effective boundaries | Suspending an ancestor blocks descendants without rewriting their stored state; recovery remains explicit and audited | Replaced owning SQL projections/context membership; no rewrite of stored lifecycle values | Ancestor/Organization/child independence, recovery and invalid hierarchy tests |
| Assignment permission inheritance | `RoleAssignment`, exact-scope candidate assembly, SQL role projections | Explicit `self` / `descendants` / `self_and_descendants` scope; default `self`; no upward/sibling/cross-Organization expansion | No assignment-scope field or inherited candidate projection | Add immutable `inheritance_scope` default `self`; workspace-only descendant modes; hierarchy-aware candidate assembly and SQL projections; revocation naturally removes derived permissions | Prevents implicit permission expansion, upward/sibling leakage and unused inheritance claims | Additive column with default; existing assignments stay `self` | Candidate, revocation, independent assignment, Memory/HTTP and SQL source tests |
| Mandatory security Policy | Policy engine and management Policy projection | Higher-layer restrictions cannot be weakened by descendants; deny overrides; future contract documented, not falsely enforced | Full hierarchical Policy Resolution Engine is explicitly deferred | Document layered resolution contract and open integration questions; preserve existing PDP at every entry point | No false claim that future policy types are enforced | None now | Existing Policy regressions; future package contract tests |
| Hybrid resource ownership | Resource ownership model in architecture specification | One authoritative owner (Organization or Workspace); availability, administration, usage and AI exposure remain distinct | Resource subsystem is not delivered in ACC-01-ORG | Document ownership/inheritance integration contract for ACC-02+ | Prevents availability being mistaken for authorization or ownership transfer | None now | Future ACC-02+ contract tests; not represented as implemented here |
| Automatic resource inheritance | Previously proposed Explicit Resource Grants | Automatic downward logical availability within Organization/Workspace hierarchy; credentials/authorization remain separate | Superseded model requires explicit decision record and integration contract | Record supersession; no simulated resource engine before actual resources exist | No inherited credential reuse or automatic AI exposure | None now | Deferred ACC-02+ validation |
| Organization/Workspace management UX | Existing technical OrganizationsPage forms | Human-readable list, creation journey with explicit initial administrator, sections, explorer, details and header context switcher | Interfaces resembled API forms; no tree, section navigation, context switcher or reachable Workspace-administration journey | Velora `DataGrid`/`SpotlightCard`-first views, accessible dialogs, lazy tree explorer, detail tabs, honest context switcher, no simulated principal discovery | Prevents local context/UI visibility from becoming authority; avoids exposing unauthorized ancestors and silently unreadable created Workspaces | None | Frontend tests, RTL/themes, hard reload, accessibility and browser acceptance |
| Audit and approvals | Canonical Audit + operator issuance/consumption | Hierarchical create/settings/lifecycle/scope changes auditable and atomic | Parent link must bind approval payload; scope field cannot be silently un-audited | Include parent in approval payload digest and execution entrypoint; existing actions remain; assignment scope immutable and staged audit remains separate | Maintains atomic business + Audit transaction and actor/operator separation | Additive SQL execution/projection functions; no Audit schema rewrite | Source contracts, payload binding tests and durable audit assertion |
| Persistence parity | MemoryManagementStore and PostgreSQLManagementStore | Hierarchical create/read/lifecycle/auth parity and H01 explicit initial Workspace administrator provisioning; no Memory fallback | Both stores lacked parent/hierarchy/effective views and an authorized initial Workspace administrator path | Shared ports + pure domain logic; additive SQL migrations `acc01_003` and `acc01_004`; Memory parity | Fail-closed on missing/corrupt hierarchy or ineligible initial administrator; no fallback | Fresh install includes `acc01_003` then `acc01_004`; explicit guarded upgrade from `acc01_002` or `acc01_003` | Memory tests, SQL projection/executor guards, Owner upgrade and restart evidence |

## 2. Approved architecture decisions

### ORG-AD-001 — Multi-Organization / Multi-Tenant

Every Organization is an independent tenant. A dedicated installation with one
Organization still uses the same multi-tenant schema, membership checks and
Policy boundaries. No single-tenant or configurable hybrid deployment mode is
introduced. Frontend selection or visibility is never authority.

### ORG-AD-002 — Hierarchical Workspaces

Workspaces are hierarchical within one Organization. A Workspace may be root or
may have one same-Organization parent. Each Workspace keeps an independent
identity; renaming does not change identity. The implementation enforces:

- exactly one owning Organization for every Workspace;
- parent and child belong to the same Organization through a composite FK and
  application checks;
- self-parenting and circular references are rejected by domain resolution and
  database trigger;
- cross-Organization parent links and moves are forbidden;
- traversal is bounded to **eight workspace levels including the root** with
  cycle-safe recursive queries and fail-closed behavior;
- parents are immutable through existing domain save and SQL trigger checks;
- reparenting and drag-and-drop restructuring are deferred and not exposed.

Existing flat Workspaces remain valid root Workspaces (`parent_workspace_id`
NULL) with no automatic reparenting.

### ORG-AD-003 — Explicit and Configurable Permission Inheritance

Workspace hierarchy does not automatically grant permissions. Assignment scope
is explicit and immutable after creation:

- `self` — This Workspace Only (default and migration-preserving);
- `descendants` — Descendants Only;
- `self_and_descendants` — This Workspace and Descendants.

Descendant modes are supported only for Workspace-scoped assignments; existing
Organization/platform assignments remain `self`. Existing direct assignments
retain exact semantics and no implicit expansion occurs during migration.
Effective candidates are assembled server-side from current active membership
and current active role assignments. Inheritance never crosses Organization
boundaries, never propagates upward, and never reaches siblings. Revoking the
source assignment removes derived permissions while independent valid
assignments remain effective. Target Workspace membership remains mandatory;
inheritance is not membership inheritance. Delegation cannot exceed the
grantor's authorized delegation scope, and newly created descendants do not
gain membership or roles automatically.

Advanced role-assignment screens and the Effective Permission Inspector are
deferred; no inheritance control is exposed in the management UI without a
backed mutation path and durable audit.

### ORG-AD-004 — Mandatory Policy Inheritance

Applicable security policies at higher levels are mandatory for descendants.
The future resolution contract is layered:

1. Platform security baseline.
2. Organization policies.
3. Ancestor Workspace policies (root to immediate parent).
4. Local Workspace policies.
5. Resource and exposure policies.

Resolution must be fail-closed and monotonic: deny overrides conflicting Allow;
allowed sets are intersected; prohibited sets are combined; maximum limits use
the most restrictive upper bound; minimum requirements use the strongest lower
bound; mandatory obligations cannot be removed by descendants; unresolved
conflicts deny. The complete hierarchical Policy Resolution Engine is
explicitly deferred. ACC-01-ORG preserves the existing PDP/Policy enforcement
and does not claim that future policy types are implemented.

### ORG-AD-005 — Hybrid Resource Ownership

A resource has exactly one authoritative owner: an Organization or a Workspace
at any valid hierarchy level. Ownership, inherited resource availability,
resource-usage authorization, resource administration, metadata disclosure and
AI exposure authorization are separate concepts. Inheritance does not transfer
ownership or duplicate physical resources/credentials. ACC-01-ORG documents
this integration contract and does not implement the Data Sources subsystem.

### ORG-AD-006 — Automatic Resource Inheritance

This decision supersedes the earlier Explicit Resource Grants model as the
default resource-sharing architecture. Conceptual availability rules:

- Organization-owned resources are logically available for governed use across
  that Organization's Workspace hierarchy.
- Workspace-owned resources are logically available for governed use throughout
  that Workspace's descendant hierarchy.
- Inheritance is downward only; no upward or sibling propagation and no
  cross-Organization availability.
- Resource identifiers remain stable. Credentials remain protected by the
  authoritative owner and are never copied into descendants.
- Availability never equals usage authorization, administration authority,
  metadata disclosure, credential access or AI exposure authority.
- Inherited resources are not automatically visible to unauthorized principals,
  published as MCP tools/REST endpoints, or exposed to AI consumers.
- Resource usage requires effective authorization in the consuming Workspace;
  owner-side and consumer-side restrictions both apply; lifecycle restrictions
  apply; revoked permissions are not restored by inheritance.
- A future per-resource inheritance opt-out remains an open product decision,
  not an implementation requirement of this package.

The complete resource-inheritance engine is deferred until the actual resource
subsystem exists. No simulated resource-sharing UI or engine is added.

### ORG-AD-007 — Effective Hierarchical Lifecycle

Stored lifecycle state and effective operational state are distinct. A Workspace
is operationally active only when its Organization is active, its own stored
state is active, every ancestor Workspace is active, and hierarchy state is
valid. Suspending an Organization blocks operational access across its entire
Workspace hierarchy; suspending a Workspace blocks its descendants without
rewriting their stored states. Reactivating an ancestor never reactivates an
independently suspended descendant and never restores revoked permissions or
memberships. Effective state and a safe blocking reason are exposed to
authorized management readers without disclosing unauthorized ancestor
identities or names.

**Safe blocking reasons:** `organization_suspended`, `workspace_suspended`,
`workspace_archived`, `ancestor_suspended`, `ancestor_archived`,
`hierarchy_invalid`. Invalid/missing/cyclic/cross-Organization/over-depth
hierarchy fails closed as blocked.

Authorized management inspection/read/list and explicit reactivation remain
available through the existing protected management path; ordinary updates and
operational context resolution require effective active state. Permanent
deletion and archival remain outside scope; the historical `archived` value is
reconstitution-only.

### ORG-AD-008 — Mutation Result and Resource Read Authorization Separation

Status: **Proposed decision record; bounded implementation authorized by
ORG-R03-OWNER-AUTH-001**, pending Owner executable validation. ORG-AD-001 through
ORG-AD-007 remain unchanged. This record grants no production enablement.

Create authority does not imply read/admin authority for the created Organization,
its Default Workspace or descendants. A committed creation must not become an
authorization failure because response hydration performs an independently
protected read afterward.

For Organization creation only, return HTTP 201 from the committed authoritative
mutation result, with a closed minimal receipt: submitted/validated Organization
name and generated Organization/Default Workspace identities. Do not fetch
resource views after commit. The receipt contains no settings, policy references,
membership, roles, permissions, operational context, secret or access promise.
Subsequent GET/discovery requests retain their existing current authorization.
No creator membership or grant is added.

The controlled OpenAPI document advances to 0.2.0 for this response-shape
adjustment; the existing v1 route and request shape remain. Bundled frontend and
Owner probe consumers validate the receipt and request any details separately.
The UI reports successful creation without automatically navigating to protected
details. This is not a retry-idempotency contract.

Workspace creation already returns a mutation-derived `WorkspaceView` without
calling the protected workspace read after commit. Workspace rename/settings/
lifecycle paths still hydrate through an independent read; their structural
post-commit response-failure risk is reported separately and is not changed by
this authorization. No frozen migration or domain authorization contract changes.

## 3. Integration contracts for ACC-02 and later packages

### Data Sources / connector ownership (ACC-02)

- Every connector/data-source definition must declare exactly one authoritative
  owner: Organization or Workspace.
- Ownership resolution must use the owning Organization/Workspace facade, never
  another context's tables directly.
- Logical availability may be derived downward by ORG-AD-006, but credentials
  remain only in the owning Secret Management boundary. Consumers receive
  protected references or brokered capability handles, not raw credentials.
- Creating a child Workspace must not duplicate connections, secret records or
  source identities.
- A resource-use authorization decision must evaluate:
  1. current session and principal eligibility;
  2. active Organization/Workspace memberships at the consuming scope;
  3. effective hierarchical lifecycle for the consuming and owning scopes;
  4. effective consumer-side permission/Policy and owner-side Policy;
  5. resource lifecycle and applicable exposure restrictions.
- Resource availability alone never authorizes query execution, administration,
  metadata disclosure or MCP/REST publication.

### Data Catalog / Discovery (ACC-03)

Catalog rows may be availability-filtered by hierarchy, but metadata disclosure
requires separate authorization. Unauthorized ancestors, siblings and resource
names must not be leaked through counts, paths or search facets. Discovery must
filter before search/count/pagination and fail closed on invalid hierarchy.

### Governed Data Access (ACC-04)

Execution boundaries must re-resolve effective hierarchical lifecycle and
permissions at request time; a previously cached availability page or frontend
selection is not authority. Revocation of a source assignment or suspension of
an ancestor must take effect on the next request.

### AI Connectivity / Exposure (ACC-05)

MCP tools/REST endpoints/AI consumer exposure are never created automatically
from inherited availability. Publication requires explicit governed exposure
authorization at the authorized scope, and owner-side restrictions remain
binding. Published access must not bypass tenant/workspace boundaries.

### Policy resolution future work

A future hierarchical Policy Resolution Engine must integrate Polymorphic Policy
documents (platform/Organization/Workspace/resource) through owned ports,
produce normalized allow/deny/indeterminate results with obligations, and be
validated with deny-overrides/intersection/monotonicity tests. Until then, this
package preserves the existing Policy engine and does not expose inheritance
controls for policy types that are not enforced.

## 4. Deferred capability register

- Advanced RBAC administration screens and Effective Permission Inspector.
- Complete mandatory hierarchical Policy Resolution Engine and inspector.
- Data Source ownership implementation, automatic resource-inheritance engine,
  resource usage authorization management and credential brokering (ACC-02+).
- AI exposure management, MCP/REST publication and advanced resource discovery.
- Enterprise audit viewer.
- Workspace reparenting and drag-and-drop restructuring.
- Permanent Organization/Workspace deletion and archival lifecycle workflow.
- Billing, subscriptions, tenant quotas and cross-Organization resource sharing.
- Business analytics dashboards, AI assistants and unrelated shell redesign.
- Persistent server-global operational context selection. The approved model
  remains per-request authoritative context selection; the header switcher only
  changes management inspection navigation and never activates operational use.
- General Workspace membership/role provisioning screens or API. Existing
  contracts preserve explicit membership; newly created Workspaces do not
  inherit membership. H01 adds only the bounded initial Workspace administrator
  provisioning option on Workspace creation (section 6); broader membership
  management remains deferred.

## 5. Security review and known limitations

- Cross-Organization parent insertion is rejected by application validation, the
  composite foreign key and hierarchy resolution.
- Cycles/self-parenting/over-depth hierarchy are rejected in domain, application
  and SQL trigger checks; corrupted state fails closed in effective projections.
- Unauthorized ancestor names/IDs are omitted from response paths; pathRestricted
  signals incomplete visibility without fabricating a root or missing nodes.
- API/static 404 and host/origin/CSRF/authority-header controls are unchanged.
- `acc01_003` and additive `acc01_004` add no runtime table grants, no role
  membership, no BYPASSRLS and no PUBLIC execution; existing runtime roles keep
  capability-scoped projections. `acc01_004` preserves `acc01_003` bytes and the
  fp005_008 Audit chain-state/capacity behavior while adding the new closed
  `workspace.initial-administration` action and one management-only executor.
- Assignment scope is immutable after creation; revocation removes derived
  permissions. Permission-scope mutation API/UI remains deferred and no
  unsupported control is exposed.
- Trigger/DDL and all new projections still require actual Owner PostgreSQL
  validation; source authoring is not SQL acceptance.
- Runtime/restart/browser acceptance evidence is not supplied by the agent.

## 6. H01 bounded implementation amendment — Workspace initial administrator

This amendment resolves the Workspace-creation usability gap without reopening
ORG-AD-001 through ORG-AD-007 or adding a general RBAC administration subsystem.

- `POST /api/v1/organizations/{organizationId}/workspaces` accepts an optional
  `administratorId`. Omitting it/null preserves legacy unprovisioned creation;
  when supplied, provisioning is explicit and never inferred from the creator.
- Provisioning requires the current authorized `workspace.create` operation,
  an active human principal, active membership in the owning Organization and
  explicit operator approval (Memory uses the existing
  `approved_administrators`/`operator_channel`; SQL binds the operator-issued
  approval subject to the initial administrator and validates active membership).
- Provisioning atomically creates only the Workspace membership, one fixed
  closed Workspace-scoped role named `Initial workspace administrator` with
  `workspace.read`, `workspace.update`, `workspace.suspend`,
  `workspace.reactivate`, and one assignment with `inheritance_scope='self'`.
  No Organization role, ancestor/sibling/descendant inheritance, caller-chosen
  role/permission input, or operator bypass is accepted.
- Workspace ownership remains the creating actor; the initial administrator is a
  separate principal and may equal the creator or another eligible member.
- A new additive migration `acc01_004` (preserving `acc01_003` bytes) adds the
  bounded executor and the closed `workspace.initial-administration` Audit action;
  the same approval transaction binds parent, initial administrator, role ID,
  assignment ID and both Audit event IDs, and rolls back business state on
  provisioning/Audit failure.
- The Workspace creation UI requires an explicit initial-administrator principal
  ID without simulated discovery, navigates to authorized Workspace details when
  the current principal is the initial administrator, and otherwise shows a safe
  notice without claiming access.
- Actual migration/execution/probe/restart/browser validation remains Owner-owned
  and pending; this amendment is source direction only.
