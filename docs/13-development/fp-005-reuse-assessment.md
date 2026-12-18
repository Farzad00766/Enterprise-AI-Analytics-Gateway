# FP-005 — source-confirmed reuse, gaps and protected boundary

This table is the original discovery checkpoint. See
[current implemented Memory/HTTP/frontend disposition](fp-005-resumed-engineering.md);
do not treat its original NEW_REQUIRED entries as still wholly absent.
PostgreSQL/protected-execution gaps remain genuine.

## Reuse classification

| Component | Classification | Exact finding |
|---|---|---|
| domain organizations/model.py, events.py | REUSE_WITH_EXTENSION | typed IDs, ownership/version/events existing; Workspace had active/archived only; suspended/reactivate now added |
| application organizations/creation.py | REUSE_WITH_EXTENSION | original create requires active initial administrator; new atomic-default entrypoint shares it |
| application organizations/ports.py | REUSE_WITH_EXTENSION | owning repository/UoW/Policy ports; lifecycle/discovery/query ports still needed |
| application context/service.py | REUSE_WITH_EXTENSION | real session/membership exact-scope checks; platform rejected; suspended recovery context needs a distinct bounded path |
| domain governance PERMISSIONS | REUSE_WITH_EXTENSION | organization.create platform, workspace.create org, workspace.edit workspace; missing lifecycle/discovery actions require closed registry extensions |
| persistence platform_grant.py and s041_002 | REUSE_AS_IS | exact initial grant only organization.create; never broaden it silently |
| persistence unit_of_work.py | BLOCKED_BY_CONTRACT | register_audit/admin/commit intentionally unavailable; test-only commit cannot be runtime authority |
| persistence coordination.py | REUSE_WITH_EXTENSION | accepted same-connection borrowed participants; test audit_intents not canonical Audit |
| persistence fp004_identity/target/configuration | REUSE_WITH_EXTENSION | Identity canonical platform actions/target fixed to FP004; don't mutate or reuse accepted target |
| Policy ReferenceEvaluator | REUSE_WITH_EXTENSION | tenant rules and principal-self existing; general platform organization management not currently authorized |
| HTTP organization/context routes | NEW_REQUIRED | no runnable protected equivalent found in controlled host |
| FP003/004 shell, session, Brand, shared-ui | REUSE_AS_IS | preserve stack, localization/RTL/themes/Studio/lazy loading; integration pages not yet implemented |
| operator initial org coordinator | NEW_REQUIRED | SEC01 approved narrow direction; explicit target admin/grants/Policy/canonical Audit atomic composition still required |
| FP006 access administration | OUT_OF_SCOPE | no general user/role/membership screens or service bypass |

No DB/private configuration read occurred. Existing accepted migration bytes
remain unchanged. Source extensions do not claim installed SQL schema support.

## Audit capacity assessment

Configured platform maximum: 4096; SQL closed append checks count before insert.
fp004_002 history verifies mandatory pending outbox before extension. Platform
history/digests reconstructed with domain validation. No external delivery.
Actual consumption on accepted FP004 target: **unverified for FP005**, no access
authorized solely to measure it. Prior FP004 evidence is not current consumption.
Remaining capacity therefore unverified.

Expected new create use case: at least organization-create and workspace-create
intents plus explicit SEC01 grant events, exact canonical event construction not
implemented yet. Admission/denial volume and validation budget remain to measure.
No arbitrary limit increase, purge, truncation or ignored mandatory Audit.
Capacity exhaustion must reject with complete mutation rollback; boundary
execution remains pending, so A38 is NOT PASS.

## Proposed isolated FP005 target — no execution authority yet

Container `eaag-fp005-postgres`, volume `eaag-fp005-postgres-data`,
database `eaag_fp005_controlled`, marker `eaag-fp005-controlled-synthetic-only-v1`.
Proposed numeric-loopback port 55485, **availability unverified**; no Docker calls
made to infer authority. Candidate image PostgreSQL 17.7 from accepted reviewed
artifact, actual local identity must be reverified before creation; no new pull.
Lineage through accepted `fp004_002`, plus only justified forward-only FP005
revisions once the Policy/Audit/UoW capability design is implemented/reviewed.
Exact runtime roles/capabilities and stage commands are not yet implemented;
do not treat this preliminary proposal as an executable harness.

Owner must separately authorize exact create/migrate/test/restart operations.
No authority is inherited from FP004. Retain all historical and FP004 containers,
volumes, clusters and private credentials. Synthetic-only new ACL-restricted
secrets; no DSN/password in argv/log/evidence. Verify target/marker/version/revision/
role/volume/cluster at each protected stage. Preserve same volume across restarts.
No create/reset/migration/DB connection has been executed for FP005.
