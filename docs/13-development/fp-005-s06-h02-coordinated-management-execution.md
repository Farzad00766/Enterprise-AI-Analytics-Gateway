# FP005 S06-H02 — Coordinated Management Execution contract

Normative safety requirements under Owner Option D, S06-AD-026–038.
Status: **H02_CONTRACT_BLOCKED_ADDITIONAL_OWNER_DECISION_REQUIRED**.
Engineering: **FP005-S06-H02_BLOCKED_ADDITIONAL_OWNER_DECISION_REQUIRED**.
This is not a complete validated contract or implementation.

## 1. Verified scope / source authority

Starting candidate:
`4d29e51f8c47131aa5687b6ee0d4f30acbd28dde31e7b49e31eafd42ad814914`.
All candidate/protected/excluded bytes and exact status/index were verified.
Snapshot: `docs/fp005-s06-h02-starting-candidate.json`.

Primary contracts read:

- FP005-D01–10 / SEC-01, `fp-005-organization-workspace.md:23–61`.
- `coordination/organization_management.py`: create/default/workspace,
  scoped reads/discovery/context, rename/settings/lifecycle and Policy.
- `coordination/initial_administration.py` and
  `initial_administration_staging.py:83–121,140–239`: active real subjects,
  operator approval, exact scopes/grants, Policy, mandatory Audit, failure latch.
- `identity/ports.py:82–83`: current OperatorAuthorization returns bool only.
- `controlled.py:228–237,262–268`: existing operator channel is process-local
  ContextVar, not independently verifiable database approval evidence.
- `s041_001_coordination.sql:1–181`: eligibility, coverage, locks, guards,
  session/effective identity and serializable restrictions.
- `fp005_target.py:11–16,30–36,46–47,53–63`: exact Identity login, no role members.
- `fp005_management_context.py:98–116`: current accepted READ COMMITTED profile.
- `scripts/fp005_postgresql.py:360–382`: actual source role provisioning contract.
- `audit-event.md:20–22,28–43`: actor, intent, atomicity and durability limits.
- Accepted S05/H01 and interoperability evidence/decision registers, original
  preflight results, S03/S04 stage handoffs and ADR-060.

All 19 private primitives were re-inspected in fp005_002–005 source together
with their actual callers: fp005_resources (7), fp005_initial_administration
(4), fp005_management_context (7) and fp005_audit (1). All are INVOKER, owned
by eaag_s02_owner, private/no runtime management grant. Their exact declarations
are preserved in prior preflight evidence and independently source-checked in
H02 evidence. This does not confer any privilege or prove live RLS.

## 2. Operation classification

Classification authority: named owning service method + validated server-side
resource facts. No route accepts a coordinated=True flag. Unknown operations deny.
For managed predicate checks, classification and execution must revalidate under
the chosen root; no caller-provided managed flag.

| Operation / existing contract | Required profile | Actor/subject/scope/Policy/approval/intent/locks/Audit |
|---|---|---|
| organization.create + default + initial administration (SEC01) | Coordinated SERIALIZABLE, never ordinary | Verified requester is business actor; explicit real active administrator is subject; exact new org/default workspace; organization.create and initial Policy; explicit operator approval; all staged effects + three success facts on one root; fixed Identity→Organization→Governance→Audit lock discipline |
| organization.suspend/reactivate when coordinated coverage exists | Coordinated SERIALIZABLE or reject if lifecycle evidence unavailable | Verified actor; existing exact org/version; canonical lifecycle Policy and coverage/continuity dependencies; no invented operator requirement; staged DB effect/success Audit atomically; managed lifecycle matrix below |
| organization.update / settings.update | If managed coordinated coverage is implicated, coordinated; otherwise existing management profile | Current actor, exact org/version and owning settings compatibility; canonical update Policy; no new membership privilege; same-root Audit; no lifecycle rewrite |
| workspace.create | Exact current owning org authorization; coordinated when managed coverage involved, otherwise existing profile | No implicit membership/grant; actor distinct from owner; workspace.create Policy; new exact workspace; same-root Audit, existing org constraints and locks |
| workspace.update/settings.update/suspend/reactivate | Coordinated when managed coverage/continuity is implicated; otherwise existing profile | Exact authoritative org+workspace+version, independent workspace permissions; settings compatibility; no inherited authority; same-root Audit |
| organization.read/list; workspace.read/list; context list/switch/scope resolution | Existing non-mutating authorized Context path, not elevated coordination | Current session/credential/scope; Policy before hydration/search/count/page; sensitive disclosure Audit as required; no lifecycle/membership writes |
| membership/role/user general administration, transfer, physical delete | Out of FP005 / deny | FP006 or unsupported, never routed to generic coordination privileges |
| ordinary Identity auth/session/bootstrap operations | Existing Identity READ COMMITTED | Existing Identity authority/write taxonomy unchanged; DB principal never business actor |

This classifies every current ManagementService operation family; exact executable
SQL signatures and profile routing remain unimplemented pending section 8.
Settings update uses canonical organization.update/workspace.update Policy;
its Audit action stays settings.update, not a new permission.

## 3. Principal / privilege matrix and feasibility evidence

| Principal | Source properties | Allowed use / insufficiency |
|---|---|---|
| eaag_s03_identity | Only runtime login enabled by FP005 provisioning, NOINHERIT, no role memberships; target verifier fixed to it | Ordinary Identity READ COMMITTED only; cannot receive unrestricted coordination credentials/privileges |
| eaag_s041_coordination | Existing NOLOGIN in FP005 provisioner; historical coordination scopes and eligibility EXECUTE | Cannot acquire a new authenticated session in this source profile; name existence is not approval for ALTER ROLE LOGIN or reuse of historical target credentials |
| eaag_s041_identity_cap / eaag_s041_governance_cap | NOLOGIN capability owners, limited existing grants/RLS | No connection acquisition; broad membership/SET ROLE would violate 026/036 |
| eaag_s02_owner / migrator/admin | Storage owner or administrative migration roles | Not runtime principals; do not use to make SEC01 pass |
| authenticated requester / business actor | Verified Identity/Context facts | Remain attributed human/service principal as contract permits, never replaced by DB login |
| target subject | Active real Identity principal chosen explicitly | Must match exact initial administrator and scope; synthetic substitute forbidden |
| operator | Current port/process-local authority | A bool/ContextVar is not independent database proof of approval |
| Policy decision | Canonical PDP result with obligations enforced | Cannot be replaced by raw action/Allow flag or DB owner |
| capability execution identity | A dedicated bounded execution profile is required | No independently usable approved profile exists in FP005 source yet |

Evidence: provisioner lines 374–379 creates ALL roles NOLOGIN, then enables LOGIN
only for ROLE=eaag_s03_identity; lines 381–382 CONNECT only for that role.
No other approved candidate source provisions a bounded management login/profile.
No actual role properties or credentials were read from a database.
An existing NOLOGIN owner can execute a definer function but cannot authenticate
a dedicated connection; changing current_user alone does not authenticate a
distinct management execution principal.

## 4. Trusted execution boundary — requirements, not implemented proof

The capability MUST independently establish all of: current authenticated
requester; same business actor; real subject; exact operation/org/workspace/
expected versions; approved Policy and all obligations; applicable operator
approval; intent/outcome binding; permitted lifecycle/continuity; root/isolation.
It MUST revalidate authoritative facts under execution locks at the final write.
Caller GUCs/selectors/current_user, bools and parameter IDs can select but never
prove that authority. Audit success events are evidence, not authorization tokens.

Approval transport remains an unresolved prerequisite beyond role acquisition:
the existing process-local operator port carries no database-verifiable
approval ID, scope/subject binding, expiry or replay-consumption fact.
This contract does NOT invent a signing issuer/key infrastructure, approval
ledger, extra privileged minting login or duplicate Policy engine. Any chosen
attestation/authoritative approval port needs explicit bounded authority.
No arbitrary SQL validator callback or caller-supplied trusted flag is allowed.

## 5. Transaction composition and failure contract

1. Server selects operation family from typed owning use case, not request flag.
2. Acquire appropriate dedicated clean connection through explicit injected
   factory; reject absent configuration, role mismatch or prior physical root.
3. Set SERIALIZABLE before begin/work for coordinated operations; inspect actual
   profile before any authorizing read. Ordinary Identity is unchanged.
4. Resolve session/actor/subject, lock/revalidate Identity→Organization→Governance,
   bind exact operation/resources/versions and approval/Policy/intent evidence.
5. Stage only owned DB mutation and required canonical evidence on the same
   Business Root; no external protected effect is authorized by this package.
6. Confirm root commit before returning success. No partial sequence counts as
   SEC01 completion. Before commit failure poisons/rolls back all staged state.
7. Required denial/failure Audit begins only after confirmed business rollback
   and termination, on a fresh allowed physical connection, preserving S05.
8. Unknown commit/rollback never becomes confirmed success/terminal failure
   fact; discard uncertain resources, expose existing sanitized error, bounded
   diagnostics, no retry/replay/fallback. Close handles through outer owner;
   never return ambiguous live connections to a reusable pool.

Serialization/deadlock: full rollback, sanitized existing conflict/unavailability
semantics; no automatic retry under existing S05 decision. Duplicate request is
not authorization to replay; canonical event-ID idempotency is not business
idempotency. No new business deduplication/recovery registry is introduced.
Any distinct prior durable-admission boundary required by canonical external
effects must remain distinct; uncommitted record is not durable admission.
Revalidate after crossing any distinct boundary; no distributed atomicity claim.

## 6. Managed lifecycle matrix

Owning domain semantics: FP005-D04 and organization-workspace contract lines 56–60;
ManagementService.lifecycle lines 185–217 and canonical optimistic version.

| Current → requested | Coverage | Contract |
|---|---|---|
| active → suspended | uncoordinated | Existing Policy/version/domain behavior unchanged |
| suspended → active | uncoordinated | Existing recovery Policy/version/domain behavior unchanged |
| suspended → suspended | either | Existing matching-version organization idempotent no-op; no fabricated second write/event |
| active → suspended | coordinated | Candidate for coordinated SERIALIZABLE; reject until dependency/continuity and independently authorized boundary is enforceable |
| suspended → active | coordinated | Candidate for coordinated SERIALIZABLE; reject until lifecycle/coverage/Policy facts validated; children remain independently suspended |
| unsupported state, stale revision, delete, transfer | either | Reject; no new transition |
| Workspace transitions | managed owning scope or otherwise | Retain owning-org/domain guards, independent authorization, version and non-repetition rules; coordination does not grant inheritance |

Existing managed_lifecycle_guard remains unchanged and fail-closed. No new
administrator policy, coverage permission set or suspension cascade is invented.

## 7. Threat model / required controls

| Threat | Required enforcing boundary / negative test |
|---|---|
| Forged context, GUC, selector, arbitrary operation | SQL entry independently validates bound evidence; reject ordinary caller/raw flags |
| Unauthorized caller / confused deputy | Dedicated restricted session profile + closed functions + canonical PDP; DB identity not actor |
| Actor / subject substitution | Session-bound principal + authoritative eligibility and exact approval/intent binding |
| Scope escalation / cross-org | Exact org/workspace/versions plus RLS and owning function scope; selectors are not grants |
| Approval replay / stale authorization | Independently validated approval validity/scope + revalidation and defined consumption; bool port insufficient |
| Direct primitive access | No runtime primitive/table grants; only exact bounded entrypoints |
| Privilege inheritance / role switching | NOINHERIT, no membership/elevation path; reject broad login/SET ROLE |
| Search path / RLS bypass | Qualified objects, fixed pg_catalog, non-owner/NOBYPASSRLS, explicit role checks and policy review |
| Concurrent lifecycle changes | SERIALIZABLE + fixed locks + versions/continuity checks; whole rollback on conflicts |
| Duplicate execution | No replay, no implicit retries, canonical identity-conflict rejection; no exactly-once claim |
| Audit omission | Mandatory exact canonical sequence + same-root commit gate; diagnostics never substitute |
| Connection leakage | Transaction-local selectors/reset/release verification, discard unknown state, no physical root reuse |
| Indeterminate commit | No definitive response/Audit, no automatic retry, sanitized diagnostics and discard |

These are REQUIRED controls, not passing SQL or mocked security tests.

## 8. Feasibility decision and narrow additional Owner decision

**H02_CONTRACT_BLOCKED_ADDITIONAL_OWNER_DECISION_REQUIRED**.

Option D/isolation/guard-refinement/migration authorization is accepted and not
re-requested. Two implementation prerequisites cannot be silently invented:

1. **Dedicated restricted authentication profile.** Existing FP005 source makes
   coordination NOLOGIN and has one Identity credential profile. H02 §5.2 says
   to request a specific decision if a new role/credential profile outside the
   authorized boundary is necessary. A new named role/profile or promoting the
   existing historical coordination role to LOGIN is such a change, not simply
   runtime injection of an existing authorized credential.
2. **Independently verifiable approval/Policy/intent binding.** H02 AD-030/031
   prohibit upstream-only bool authority; existing OperatorAuthorization provides
   exactly bool and controlled operator_channel is process-local. No approved
   source defines its independent SQL validation authority. A real login alone
   does not solve this second trust boundary.

Minimum proposed decision: authorize a new *source-only* bounded management
connection/credential-profile contract (name/role and least-privilege isolation
from ordinary Identity), with provisioning deferred to S07/S08; and select/approve
a bounded authoritative one-operation approval binding mechanism/issuer ownership
so capability SQL can validate actor, subject, resources, Policy, intent, validity
and replay semantics independently. Prefer reuse of an existing authority if the
Owner can identify its exact approved port/source contract. Do not approve actual
credentials, provisioning or a general-purpose approval/automation platform.

Alternative reuse of eaag_s041_coordination must explicitly authorize its changed
LOGIN/profile contract and prove it is bounded, not inherit historical broad
test grants. Do not reuse retained target secrets. An arbitrary ContextVar/bool
or caller-set GUC, an owner check, or mock attestation cannot satisfy AD-030/031.

No protected Python/configuration/infrastructure file was changed. A new profile
can be additive source, but role/issuer authority must be decided, not guessed.
No migration created, because §6 explicitly requires feasibility before SQL.

## 9. Remaining scope and evidence

CAP-01–20 and all 30 execution negative controls remain UNEXECUTED for H02 runtime;
the trusted execution mechanism does not exist. Source/preservation tests are
not labelled capability passes. Machine-readable evidence separates these.
S06 WP01–09 remain incomplete except discovery/decision/preservation increments;
the old static session_user conflict is superseded by approved Option D but not
yet resolved at implementation level.
Preserve accepted S05/H01/interoperability, failed history and exact migration
graph. S07/S08/FP006 NOT_STARTED; Gate A BLOCKED; Production DISABLED.
Live backlog: actual profiles/roles/PUBLIC/privileges/RLS/SQL/isolation/locking,
approval validity/replay/TOCTOU, real SEC01 subject, same-root evidence, mixed
Audit, pool cleanup/ambiguity, contention/capacity/crash windows. None executed.
