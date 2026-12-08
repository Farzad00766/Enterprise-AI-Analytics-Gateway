# Phase 1 — Slice 04.1 final isolated validation closeout

## 1. Executive outcome

**Successfully validated within the authorized isolated scope.** Review of actual user
execution evidence confirms **283 unique passing tests: 177 non-database + 106 PostgreSQL**,
zero failures/errors/skips and combined exit code0. The coordination suite passed20/20;
the targeted suite passed5/5. User Foundation validation passed with zero errors/warnings.
No discrepancy with the reported totals was found. This is not production security approval,
full backlog completion, ADR acceptance or authorization to begin the next slice.

This closeout changes documentation/evidence-review artifacts only. The reviewer performed
no Docker operation, migration, PostgreSQL test, dependency installation, implementation
change, stage, commit or push. Historical reports describe their original execution state
and remain unchanged; this report supersedes their pending-validation assessments only.

## 2. Actual user execution evidence reviewed

All paths below are under `docs/`. JSON fields were checked against individual test outcome
lines, distinct IDs, original test IDs and implementation assertions—not just console totals.
The [machine-readable review](../slice-04-1-final-evidence-review.json) lists module counts,
targeted/coordination test IDs, retained original IDs and historical hash comparisons.

| Artifact | Verified result |
|---|---|
| [remediation-diagnostic-before](../slice-04-1-remediation-diagnostic-before.json) | Head s041_002; required owner helper EXECUTE false; sourceDefectPresent true |
| [remediation-diagnostic-reproduction](../slice-04-1-remediation-diagnostic-reproduction.json) | One controlled test, expected error/exit1; exact safe42501 classification |
| [remediation-migration](../slice-04-1-remediation-migration-results.json) | s041_002→s041_003; existingDataPreserved true |
| [remediation-repeat-migration](../slice-04-1-remediation-repeat-migration-results.json) | s041_003→s041_003; existingDataPreserved true |
| [remediation-diagnostic-after](../slice-04-1-remediation-diagnostic-after.json) | Required owner helper EXECUTE true; sourceDefectPresent false |
| [remediation-targeted](../slice-04-1-remediation-targeted-results.json) |5/5, empty failure/error/skip arrays, exit0 |
| [remediation-postgresql](../slice-04-1-remediation-postgresql-results.json) |20/20 distinct coordination tests, empty failure/error/skip arrays, exit0 |
| [remediation-all](../slice-04-1-remediation-all-results.json) |283/283 distinct tests, all individual outcomes ok, empty failure/error/skip arrays, exit0 |
| [remediation-user-foundation](../slice-04-1-remediation-user-foundation.json) |passed true; errors/warnings empty; JSON Schema and OpenAPI required |

The successful test reports contain their exact `python scripts/run_slice041_tests.py`
commands, including suite/DB opt-in/output selection. Migration/diagnostic JSON does not
contain process exit codes; successful transitions/catalog facts are present, while their
successful command exits are user-reported. Foundation JSON records passed=true, not a
process exit-code field. No missing field is invented. Evidence is local user-provided
execution output, not signed independent attestation or a fresh reviewer-run DB examination.

## 3. Original four PostgreSQL errors

The preserved [original PostgreSQL report](../slice-04-1-postgresql-results.json) has17 tests,
13 passes, four errors, no assertion failures/skips, exit1. The preserved
[original combined report](../slice-04-1-all-results.json) has274 tests,270 passes, the same
four errors, no assertion failures/skips, exit1. The failed methods were:

- `test_audit_failure_rolls_back_identity`
- `test_c_disable_races_role_change`
- `test_disable_and_last_administrator_protection`
- `test_multi_organization_rejection_is_atomic`

All reached coordinated disablement and raised the sanitized `Database operation denied`
before the intended assertion boundary. All four appear with outcome `ok` after correction.
The failures and controlled reproduction remain failures historically; they are not rewritten.

## 4. Confirmed root cause

The NOLOGIN Identity capability owner `eaag_s041_identity_cap` lacked EXECUTE on
`organization.valid_identifier(text)`. Identity Principal/Session identifier CHECKs depend
on that predicate during tuple updates. `identity.disable_coordinated` executes as its
SECURITY DEFINER owner, not with the caller's helper privileges. PUBLIC execution had
been revoked; the owner grant was missing despite correct mutation-column/schema grants.

Before-catalog evidence confirms owner identity, CHECK dependency and missing EXECUTE.
Controlled reproduction confirms:

| Field | Actual value |
|---|---|
| SQLSTATE |42501 |
| Category |insufficient-privilege |
| Stage |identifier-check-function-execute |
| Capability |identity.disable_coordinated |

This closes the original attribution uncertainty in the historical remediation report;
it does not establish that every conceivable capability/constraint dependency is covered.

## 5. Corrective migration

Reviewed actual [s041_003 source](../../infrastructure/database/migrations/versions/s041_003_identifier_check_privilege.py):
revision s041_003, down_revision s041_002, one upgrade statement:

```sql
GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) TO eaag_s041_identity_cap;
```

User evidence confirms forward upgrade and idempotent repeat provisioning at s041_003.
No applied migration was rewritten; no capability body, RLS policy, ownership, trigger,
expected-version check, session revocation or audit requirement was removed by this repair.

## 6. Before-and-after privilege assessment

The only changed `executePrivileges` observation is the missing helper dependency false→true.
Coordinator EXECUTE on disablement remains true; ordinary tenant/access EXECUTE remains
false. Restricted-role tests additionally confirm standalone Identity login cannot invoke
the coordinated mutation. Identity-owner predicate SELECT/update-column and schema-USAGE
facts are true before/after. Principal/session tables have no Identity RLS in either snapshot;
the fix did not disable an existing Identity policy. Tenant RLS remains a separate defense.

Both capability owners remain NOLOGIN. All three inspected coordination/capability roles
remain non-superuser, NOBYPASSRLS, without CREATE ROLE/CREATE DATABASE. Definer owner names
and fixed safe search-path flags remain unchanged. The pure invoker identifier helper's
fixed-search-path flag is false before/after; this is not a newly unsafe definer function.
Do not generalize these catalog facts to unrestricted SQL, every table, or every deployment.

## 7. Migration preservation evidence and limitations

Both migration reports record249 Organization rows,106 Workspace rows and1 Installation
row, with existingDataPreserved=true. Principals, credentials, organization/workspace
memberships, roles, role-permission bindings and assignments each contained0 rows.
Thus non-empty preservation is demonstrated only for the listed Organization/Workspace/
Installation fixtures. Empty-table preservation does not prove a populated Identity/
Membership/Governance upgrade. Offline fixture-administrator before/after fingerprints
were compared by provisioning; fingerprints/secret rows were not exported. This is not a
backup/restore, production migration, crash-recovery or arbitrary-population certification.

## 8. Targeted regression results

Five targeted tests passed, with exact names recorded in the machine review:
identifier-helper dependency and positive disablement; last-administrator protection;
audit/session rollback; ordinary-role invocation denial; missing authority/stale version.
The diagnostics include SQLSTATE23514, category `business-invariant`, stage
`administrator-continuity`, capability `identity.disable_coordinated`. The last-admin test
expects InvariantViolation on the second disablement after one administrator was removed.
The test outcome is `ok`; the overall error/failure arrays are empty. This diagnostic is
successful negative enforcement, not an unsuccessful test or a residual privilege error.

## 9. Full PostgreSQL results

All20 coordination integration methods passed, including:

| Evidence group | Passing method(s), `test_` prefix omitted |
|---|---|
| Authorized disable/last-admin |disable_and_last_administrator_protection; identifier_check_dependency_is_granted_only_to_capability_owner |
| Assignment/membership races |a_disable_races_assignment_revocation; b_disable_races_membership_revocation |
| Role/multi-organization/discovery races |c_disable_races_role_change; d_multi_organization_disable_races_revocation; e_membership_and_enrollment_discovery_phantom |
| Atomic multi-organization rejection |multi_organization_rejection_is_atomic |
| Authoritative scoped facts |authoritative_projection_and_unknown_identity |
| Actual platform bootstrap/replay |actual_bootstrap_and_replay; concurrent_bootstrap_actual_grant_exactly_once |
| Participant rollback |bootstrap_late_failure_rolls_back_all_participants; bootstrap_participant_failure_matrix |
| Required audit rollback |audit_failure_rolls_back_identity; membership_audit_failure_has_no_committed_record |
| Restricted boundaries |database_privilege_separation; legacy_identity_path_cannot_disable_managed_subject; ordinary_roles_cannot_invoke_coordinated_disablement |
| Platform continuity/authority/version |initial_platform_principal_cannot_be_disabled; missing_authority_and_stale_version_leave_identity_unchanged |

## 10. Combined regression results

The283 parsed individual outcomes are unique and all `ok`. All original274 test IDs are
retained; additions are6 non-DB diagnostic/race-helper tests and3 coordination DB tests.
Standalone targeted/coordination executions are subsets and are **not added again** to283.

| Category/module | Passing tests |
|---|---:|
| Non-database domain/application/architecture/contracts/fixtures |177 |
| `test_postgresql` — original persistence |31 |
| `test_identity_postgresql` |34 |
| `test_access_postgresql` |21 |
| `test_coordinated_postgresql` |20 |
| PostgreSQL subtotal |106 |
| Total |283 |

## 11. Foundation validation

Actual user output requires JSON Schema/OpenAPI, passed=true and has zero errors/warnings.
It checks60 ADRs,25 schemas,41 OpenAPI operations and18 backlog tasks. Environment recorded:
Python3.12.10, win32/AMD64. This is structural documentation/contract evidence, not production
functionality, licensing, dependency approval, recovery, performance or semantic authorization.
The earlier implementation checks remain historical evidence; they were not rerun as DB
tests or used to replace the user's actual corrected execution results.
During this documentation-only closeout the reviewer also executed
`python scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/slice-04-1-closeout-foundation.json`
using the existing validation interpreter: exit0, passed=true, zero errors/warnings.
The [new closeout output](../slice-04-1-closeout-foundation.json) does not overwrite the
user's Foundation report. No product or PostgreSQL test was rerun for closeout.

## 12. Cross-context administrator continuity

Real restricted-role execution now validates authoritative principal disablement, session
revocation and configured organization administrative coverage in one local transaction.
Membership/assignment revocation and role permission removal races retain coverage;
multi-organization violations reject the whole operation. Legacy direct Identity mutation
of managed subjects remains denied. Coverage is still an explicitly configured isolated
permission set, not a finalized product administrator bundle or universal bypass.
Managed organization suspension/reactivation remains blocked pending reviewed lifecycle/
retention semantics; general workspace/platform administrative workflows were not added.

## 13. Atomic bootstrap

Actual platform RoleAssignment is persisted in the same transaction as Principal/credential,
capability consumption, initialized installation and synthetic audit. Success/replay,
concurrent redemption, late participant failure/rollback/retry, initial-subject protection
and the34 original Identity regressions pass. The candidate initial role remains restricted
to `organization.create`. This establishes the tested local mechanism, not production
operator assurance, general platform administration, real OIDC or emergency recovery.

## 14. Audit/session rollback

Source review confirms the passing audit test observes disabled principal state **at audit
staging**, records that the intended stage was reached, rejects mandatory audit, and reads
active principal/unrevoked session after rollback from separate owning transactions. Its
successful retry persists session revocation. An early permission denial cannot satisfy
these assertions. Evidence is transaction-local synthetic audit only: durable delivery,
integrity, retention, outage capacity and complete denied-request attribution remain open.

## 15. Concurrency evidence and remaining limits

Reviewed hardened test helpers: A/B/D/E preflight each competing operation through its
commit boundary, intercepting only final commit for rollback before racing. Unexpected
AuthorizationDenied—including `Database operation denied`—is rethrown. Only E's explicit
inactive-principal reason and bootstrap's initialized-installation reason are allowlisted.
Expected invariant reasons or actual40001/40P01 evidence are required for other rejected
transactions. C preflights disablement and requires the shared-coverage role edit to deny.
Independent connections, bounded barriers/timeouts, exactly-one-commit checks where applicable
and final authoritative coverage checks are present. They did not pass simply because
disablement lacked permission; successful preflights/positive tests establish the contrary.

The aggregate reports do not retain each internal lock acquisition or race winner. Barrier
start does not prove every SQL interleaving, SSI schedule, absence of deadlocks, fairness,
throughput, arbitrary multi-tenant load or recovery under network commit ambiguity. No
instantaneous recall of returned decisions/committed effects or production revocation-SLO
guarantee is claimed. Runtime execution/delivery reauthorization remains future work.

## 16. Least-privilege conclusion

The narrow repair is supported by actual catalog and restricted-login positive/negative
tests; no need for broad grants, owner switching, RLS removal or guard bypass was found.
The combined suite retains original tenant RLS/pooling/Identity credential separation tests.
This demonstrates named fixture boundaries on the tested setup, not security against all
compromised trusted runtimes, malicious privileged operators, arbitrary SQL/GUC manipulation
or all possible permission combinations. Production grants/deployment still require review.

## 17. Historical preservation

Compared available pre-Slice04.1 and pre-remediation hash inventories:226 and253 protected
paths respectively, **zero changed/missing**. These include original failed reports where
they existed in the earlier inventory, historical benchmarks/reports, original ADR bodies,
dependency locks, resources/images and frozen migrations. The closeout also captures a
fresh846-file inventory including every before/reproduction/after/migration/pass artifact;
final comparison is in the [closeout inventory](../slice-04-1-final-closeout-inventory.json).
No historical evidence file is overwritten. Records introduced after older snapshots can
only be checked against the fresh snapshot, not retrospectively authenticated. The missing
historical DB contents noted in the original Slice04.1 baseline remain unrecoverable from
repository hashes; this closeout makes no broader historical database-preservation claim.

## 18. Individual backlog disposition

All six affected tasks remain **Partially complete**; original titles/dependencies unchanged.

| Task | Original acceptance assessed / current isolated evidence | Remaining completion work |
|---|---|---|
| P1-002 Composition and application ports |Host/foreign-context boundary exercised by architecture tests; explicit shared UoW/participants validated |Architecture-owner review/approval and full intended port/composition deliverable review; protected composition not enabled |
| P1-004 Organization domain |Immutable scope/uniqueness/creation regressions retained; cross-context last-admin now exercised |Reviewed managed suspension/reactivation and dependency-retention semantics; no full lifecycle/release approval |
| P1-006 Identity abstraction |Issuer/subject/type/disabled-state mapping regressions and authoritative minimal projections retained |Production Identity/service-credential integration and review; no real OIDC verification claim |
| P1-007 Membership management |Foreign/stale-edit/version/last-admin cases and cross-context races validated |Group management; product/security last-admin review; production policy/audit integration |
| P1-008 Roles and permissions |Scope/delegation negatives, candidate resolution and fixed initial platform grant validated |Production delegation authority; general platform/resource-level authorization; approved catalogue/admin coverage semantics |
| P1-013 Local authentication and optional OIDC adapter |No-default/replay/race subset and actual atomic bootstrap now validated |Canonical P1-009/010/011/012 production dependencies; real operator verification/OIDC/emergency recovery/durable audit/key custody and security review |

Passing a task's isolated test subset is not reviewed completion of its entire acceptance
and Definition of Done. No later task or global Platform Foundation gate is marked Complete.

## 19. VAL disposition

VAL-001/002/006/013/016/017 all remain **Open**, with their original criteria/gates intact.
001 requires licensing/legal approval;002 production platform/dependency approval;006 final
policy combining/ABAC/mandatory obligations/runtime PEPs;013 real Secret Management;
016 real operator assurance/recovery/OIDC/bootstrap security approval;017 durable production
audit/outage/integrity/retention. Local transaction/eligibility/bootstrap evidence supplements
006/016/017 but cannot resolve those broader requirements.

## 20. ADR-060 recommendation

Actual evidence now supports its single-physical-transaction participants, authoritative
minimal facts, scoped lock/SSI race scenarios, narrow static capability ownership and
cross-context commit/rollback direction. The missing CHECK dependency and forward repair
show why definer dependency inventories must be included in architectural/security review.

**Recommend architecture-owner review for acceptance of the local single-database participant
direction**, with production deployment/privilege review, lifecycle semantics, configured
administrator permission policy, durable audit and operational contention/recovery limitations
explicitly retained. Do not blanket-approve all SSI schedules or production readiness from
these tests. ADR-060 remains **Proposed**, unchanged, until explicit architecture approval;
no approval is inferred from this closeout.

## 21. Remaining production blockers and separate readiness

| Area | Assessment |
|---|---|
| Transaction coordination / authoritative eligibility |Validated for the named isolated tests |
| Organization/multi-organization continuity and disablement |Validated exercised paths/races; lifecycle expansion still blocked |
| Fixed platform grant / atomic bootstrap |Validated isolated actual persistence; no general production entitlement |
| Database least privilege |Named role/catalog restrictions validated; production deployment/security review pending |
| Synthetic audit rollback |Validated; production durability/retention/integrity not implemented |
| Existing Identity / Membership / Governance |Original regressions retained and passing |
| Product permission catalogue/delegation |Candidate semantics; final policy/approval pending |
| Production dependency approval / VAL gates |Open/blocked as above |
| Protected runtime / production deployment |Disabled / not authorized |

## 22. Prerequisites for independently justified Slice05 / P1-009 / P1-010

This evidence removes the specific unvalidated transaction/disablement/bootstrap blocker
for planning isolated dependent work. **Conditionally ready for review and separate explicit
authorization**, not started or automatically authorized. Before coding: approve the next
bounded scope and task dependency subset, review ADR-060/current authoritative facade
contracts, classify unresolved P1-006/007/008 items as blocking or explicitly non-blocking
for that subset, define forged-selector/stale-context/expiry/revocation/unknown-obligation
negative acceptance, and preserve deny-default synthetic boundaries. P1-009 precedes dependent
P1-010 work; general resource policy, durable audit/secrets and protected runtime are not
silently pulled into an isolated context/typed-policy abstraction task. No Central Policy
Engine implementation or production effect is initiated by this closeout.
