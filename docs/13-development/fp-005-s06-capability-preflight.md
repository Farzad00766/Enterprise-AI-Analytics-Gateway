# FP005 S06 capability envelope — preflight contract conflict

Status: **FP005-S06_BLOCKED_COORDINATED_WRITER_CONTRACT**.
The fp005_006/verifier/graph authorization is recorded and is NOT re-requested.
No new migration, grants, trigger changes, verifier changes or runtime activation
were performed after finding the security-contract conflict below.

## Verified checkpoint and current authorization

Current snapshot `docs/fp005-s06-capability-starting-candidate.json` preserves
exact SHA256 `5aaef345d6c2e9887a8d5db19621f35bd275579f57f298023dde160b1db5cb32`.
117 proposed / 24 modified / 93 new / 115 direct / 1891 protected /
18 exclusions / two self exceptions, full Git identity/status/index/hash bindings
verified. [Bounded interoperability acceptance](fp-005-s06-interoperability-owner-acceptance.md)
and [AD-011–025](fp-005-s06-audit-decisions.md) are recorded separately from execution.

## C01 — independently confirmed original source deficiency

The verifier requires EXECUTE on `organization.fp005_management_allowed()`,
but no approved migration defines that function. Current verifier revision is
fp005_001, not the accepted source head fp005_005. Private source primitives
exist in fp005_002–005 but are not an operational privilege envelope.
The runtime caller is fixed to eaag_s03_identity; its prohibited direct-table,
membership/superuser/BYPASSRLS/ownership checks cannot be removed to make it work.
Verifier and graph-test before hashes/classifications are in the decision register.

The Owner has now authorized fp005_006 → fp005_005, expected exact 22-revision
graph with FP004 head fp004_002. This solves the previous authorization stop,
not the compatibility of the execution contract.

## C02 — prerequisite capability matrix before SQL implementation

The matrix deliberately separates known private primitives from unapproved
runtime elevation semantics. No role, signature or permission is invented.
Exact private definitions/owners are machine-inventoried in the preflight JSON.

| Requirement / operation | Existing SQL function / source | Caller / owner / mode / privilege | Data, scope, actor and transaction | Audit, failure, validation |
|---|---|---|---|---|
| S06-01 readiness | organization.fp005_management_allowed(), referenced in fp005_target.py | Runtime caller eaag_s03_identity; owner/mode/predicate contract not yet implementable around conflict below | Read-only readiness must inspect real security prerequisites, not mutate or authorize | Missing/unknown fail closed; source definition absent, CAP scenarios not executed |
| S06-03 current Identity facts | identity.context_session(text), principal_eligibility(text); context locks/projections in fp005_004 | Existing narrow read owners plus private INVOKER primitives; operational exposure requires reviewed elevation | Valid session digest, active authoritative principal; same READ COMMITTED root and fixed lock order | Central Policy/revalidation still mandatory; actual roles/RLS S08 |
| S06-02/04 organization/workspace persistence | seven organization.fp005_resource_* definitions in fp005_002 | Private owner eaag_s02_owner, INVOKER; runtime has no direct table authority | Selector is not authority, immutable scope/version/domain invariants; same Business Root | Same-root Audit before success; final owning capability must not bypass legacy guards |
| SEC01 organization/workspace memberships | organization.fp005_initial_memberships(text,text,text) and matching facts, fp005_003 | Private owner eaag_s02_owner, INVOKER; runtime caller eaag_s03_identity cannot pass existing coordinated-writer trigger for real subjects | Existing active Identity subject, exact new org/default workspace, independent membership; same Business Root | Mandatory three-event SEC01; HARD CONFLICT below, not deferred to live |
| SEC01 exact grants | governance.fp005_initial_grants(text,text,text,text,text,text,text) and facts | Same private owner/mode; closed grant literals, not generic role management | Explicit subject/scope/version validation; existing trigger also protects grant tables | No FP006 permission expansion; controlled elevation contract unresolved |
| S06-03 scoped candidates/roles/platform facts | fp005_004 context/candidate projections | Private INVOKER owner eaag_s02_owner; no runtime EXECUTE granted | Session-bound facts, authorization-before-hydration, Identity→Organization→Governance locks | Projections are not final Allow; no discovery bypass |
| S06-04 canonical platform Audit | audit.fp005_append_management with exact signature in fp005_005 | Private INVOKER owner eaag_s02_owner; existing fp004 history/Identity capabilities retain their separate owners | Same canonical chain/outbox, closed actor/action/resource validation; Business/Audit-only roots | No new chain or diagnostic substitution; privilege/RLS expansion must be reviewed |

Existing named roles are not automatically permission to assign any of them new
cross-context write powers. Existing role names/privileges are inventoried;
test-provisioning grants are not operational authority.

## Actual hard conflict — real Identity subjects cannot enter SEC01

Source: `infrastructure/database/migrations/versions/s041_001_coordination.sql`.

`governance.coordinated_writer_guard()`:

- Lines 139–140 derives actual_principal using identity.principal_eligibility.
- Lines 146–147 rejects when managed OR actual_principal and session_user is not
  eaag_s041_coordination / eaag_s02_migrator / eaag_s02_admin.
- Lines 149–150 requires SERIALIZABLE when session_user is eaag_s041_coordination.
- Lines 156–165 attach this trigger to memberships and Governance write tables.

Accepted FP005 contracts require:

- Runtime login eaag_s03_identity (`fp005_target.py:13,30–36,46–47`).
- Valid active Identity subjects in SEC01 (S03 initial-administration contracts).
- READ COMMITTED and one physical root (accepted S04/S05 decisions).
- No direct runtime table privileges, role-membership/SET ROLE bypass or extra
  transaction (AD-017/018/022 and prior decisions).

For the first legitimate organization membership insert, actual_principal=true
even before administrative_coverage exists. The guard therefore rejects
eaag_s03_identity. SECURITY DEFINER changes current_user, not session_user;
changing a function owner alone cannot satisfy that condition.

Switching to the coordination login also conflicts with the fixed Identity
runtime login and, under READ COMMITTED, hits the SERIALIZABLE requirement.
Migrator/admin runtime logins are not an acceptable operational workaround.
Using a nonexistent synthetic principal to make actual_principal=false is not
valid Identity/SEC01 authority.

This is a deterministic static source conflict and a faithfully labelled
predicate model, not an executed PostgreSQL error or a driver/pool test.
No later migration replaces either guard in the approved graph.

## Related lifecycle constraint

`organization.managed_lifecycle_guard()` lines 169–181 denies any organization
status transition when its coverage is coordinated, unconditionally with
`managed lifecycle semantics unresolved`. It is not claimed that every new FP005
organization is marked coordinated; the conflict applies to those satisfying
the actual coverage predicate. Scope must explicitly retain denied behavior or
approve a bounded continuity-preserving lifecycle path before general availability.

S01's owning contract (`fp-005-s01-persistence.md:40–49`) explicitly retains both
guards and states a future capability design must resolve them; no guard bypass
was approved. S03 assigns S06 final bounded capability ownership, but does not
define a replacement coordinated-writer/lifecycle authority mechanism.
Current migration authorization grants source work, not permission to weaken
these security invariants or silently change the approved runtime profile.

## Exact Owner decision needed — not migration authorization again

Recommended minimum: approve an explicit bounded FP005 security contract for:

1. How the existing eaag_s03_identity / READ COMMITTED same-root SEC01 path can
   insert initial memberships and exact grants for real Identity subjects while
   retaining eligibility, exact new-org/default-workspace bindings, explicit
   operator approval, canonical Policy, mandatory Audit and administrator continuity.
2. Which trusted non-login owning capability roles may exercise that path and
   how a database guard distinguishes it from caller-forgeable selector/GUC input.
3. Whether/how coordinated managed organization lifecycle is supported, retaining
   continuity guarantees; no unconditional removal/disable/allowlist widening.
4. Permission to implement only that approved guard refinement forward in the
   already authorized fp005_006; historical migration files remain unchanged.

Alternative requiring explicit Owner architectural change: redesign the runtime
login/isolation/coordination profile. Not recommended as a routine envelope fix;
it conflicts with currently accepted READ COMMITTED and fixed Identity role.
Reducing SEC01 scope to synthetic/unmanaged subjects is also not a valid silent
scope reduction. No such alternatives are implemented.

This does not request S06-AD-011–025, the verifier/graph authorization or
fp005_006 authorization again. It requests the unresolved security semantics
needed before selecting roles/privileges or altering guard behavior.

## Work state / stage boundaries

C01 source deficiency verified. C02 prerequisite matrix exposes the conflict.
C03–08, full capability SQL/verifier/graph change, CAP-01–20 and new runtime/
logging/lifecycle/activation integration remain UNIMPLEMENTED at this stop.
Existing interoperability source is accepted and unchanged; full baseline
regressions may be rerun as preservation checks, not capability completion.

The authorized metadata remains revision fp005_006 / predecessor fp005_005;
it is NOT an implemented revision. Current source graph remains the accepted
21 revisions, heads fp004_002 / fp005_005, with no rewritten source or merge.

S07 retains Owner-operated harness and chain wiring; not implemented. S08
retains actual migration/object/role/effective privilege/PUBLIC/search_path/RLS,
session_user/current_user behavior, scope/actor/transaction/locks/concurrency,
mixed Audit appends, capacity/crash windows, real pool cleanup and ambiguity.
The guard conflict is a SOURCE requirement, not moved to S08 to claim success.
No SQL, Docker, credentials, dependencies, production handlers or activation.
Gate A BLOCKED; Production DISABLED; A01–A55 unchanged; S07/S08/FP006 NOT_STARTED.
