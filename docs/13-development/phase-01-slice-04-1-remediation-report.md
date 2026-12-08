# Slice 04.1 targeted PostgreSQL remediation report

## Original evidence and scope

User provisioning succeeded twice. Actual original coordination result:
**17 executed, 13 passed, 4 errors, 0 assertion failures/skips, exit 1**.
Combined: **274 executed, 270 passed, 4 errors, 0 skips, exit 1**.
User Foundation passed with no errors/warnings. These files are retained unchanged:
[PostgreSQL](../slice-04-1-postgresql-results.json),
[combined](../slice-04-1-all-results.json),
[Foundation](../slice-04-1-user-foundation.json).

Failures: `test_audit_failure_rolls_back_identity`, `test_c_disable_races_role_change`,
`test_disable_and_last_administrator_protection`,
`test_multi_organization_rejection_is_atomic`. All hit sanitized
`AuthorizationDenied("Database operation denied")` in coordinated disablement before
the intended audit/business boundary. Existing passing race tests are not proof that
the failed disablement path was safe or operational.

This is targeted remediation only, not a new slice or architectural rewrite. No Docker,
migration, PostgreSQL test, stage, commit, push or database/volume reset was executed by
the agent. The user retains those execution responsibilities.

## Confirmed source defect versus pending runtime attribution

The applied source lineage is s04_003 → s041_001 → s041_002. The user's successful
provisioning evidence supports s041_002 as the current head; a read-only user diagnostic
must verify actual catalogs before correction. Those applied migrations remain unchanged.

**Confirmed static defect:** s041_001 makes `identity.disable_coordinated` SECURITY DEFINER
owned by `eaag_s041_identity_cap`, a NOLOGIN role with no inherited runtime privileges.
It grants SELECT/UPDATE columns, schema USAGE, and nested Governance capability execution,
but omits EXECUTE of `organization.valid_identifier(text)` for this owner. s02_001 revokes
PUBLIC execution of Organization functions. Provisioning grants the helper to the ordinary
coordinator, not to the Identity capability owner. Caller privileges do not flow into a
SECURITY DEFINER function. s03_001's Principal CHECK (and Session identifier CHECK) invokes
that helper. PostgreSQL re-evaluates CHECKs for updated tuples, even though disablement
does not change the identifier. Thus the helper is a required capability-owner dependency.

The sanitized report's translation branch identifies SQLSTATE **42501**, but the original
driver message and exact failing nested call were not captured. The missing dependency is
source-proven; **attribution of the four observed runtime failures remains pending** user
catalog/allowlisted single-test diagnostics. Do not label an unexecuted diagnostic confirmed.
The handoff requires matching catalog facts and the safe failure stage before applying the
candidate; unexpected facts stop the procedure rather than inviting additional guessed grants.

## End-to-end trace and independent hypothesis review

1. Application requires synthetic explicit operator approval and a deny-default exact
   authority decision; unsupported obligations deny. Current actor/target projections and
   expected version are checked within the coordinated transaction.
2. One physical SERIALIZABLE PostgreSQL transaction invokes the disable capability.
3. CURRENT_USER becomes the Identity capability owner; SESSION_USER remains the restricted
   coordinator. Principal namespace405 precedes sorted organization namespace404 locks.
4. Principal UPDATE performs version/status predicates, immutable/managed/platform triggers
   and CHECK validation. Missing helper execution can fail here with 42501.
5. Session revocation also validates its identifier CHECK. Then Governance continuity checks
   required permission coverage. Only afterward is mandatory audit staged and commit attempted.

| Hypothesis | Source evidence / runtime status |
|---|---|
| Missing coordinator EXECUTE on disable | Explicit grant exists; catalog probe verifies |
| Missing schema USAGE | Required owner schemas explicitly granted; probe verifies |
| Insufficient definer owner privilege | Helper EXECUTE missing in source: identified defect |
| SELECT needed for predicates/expressions | Principal ID/type/status/version SELECT present; probe verifies |
| Principal UPDATE columns | status/version UPDATE present; probe verifies |
| Session revocation | principal_id SELECT/revoked UPDATE present; identifier CHECK also needs helper |
| RLS rejection | Identity tables have no RLS in source; Governance owner read policies exist; actual flags probed |
| Nested execution identity | Definer owners are explicit; invoker legacy guard sees Identity capability owner |
| Legacy guard rejects new path | Source exempts CURRENT_USER Identity capability owner; guard is not removed |
| Transaction context | SERIALIZABLE explicitly set; platform disable has no fake tenant GUC; locks unchanged |
| Expected version | App version validation precedes capability; SQL CAS also retained |
| Exception translation | 42501 intentionally sanitized; public behavior unchanged |
| Provision initialization | Helper granted to Governance owner/coordinator, not Identity owner |
| Invalid fixture | Active principals/version1/two coverage assignments created; positive preflight now enforced |

## Narrow correction and least privilege

New forward-only candidate **s041_003**, down_revision s041_002, executes exactly:

```sql
GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) TO eaag_s041_identity_cap;
```

The predicate validates identifier shape; it grants no read/write access. No runtime login
acquires table/credential access, owner membership, SET ROLE, SUPERUSER or BYPASSRLS.
No RLS policy, trigger, capability body/search_path, expected-version guard, session revocation,
audit requirement or platform bootstrap workflow changes. No prior revision is edited.
This is a candidate justified by the source dependency, **not applied or runtime-proven**.

Provisioning gains mandatory fresh output selection so the original successful migration
evidence is not overwritten. Its existing data-preservation check and role restrictions remain.

## Secure diagnostics

`scripts/diagnose_slice041.py` performs fixed read-only catalog queries under the existing
verified migration login; it neither assumes owner roles nor mutates state. It exports only
role/privilege flags, owner/search-path booleans, dependency presence and migration head.
It never exports credential rows, SQL parameters or driver exception text.

Opt-in ContextVar test collection in persistence records only closed SQLSTATE/category/
stage/capability values. Exact recognized driver-message comparisons happen in memory;
raw messages/context/details never enter an event. Missing privilege, explicit legacy guard,
continuity constraint, serialization/deadlock and unknown failure categories remain distinct.
Unknown messages are classified generically. Default collection is off; database_call still
returns the same sanitized public exceptions with suppressed causes. No general raw-error
logging switch was introduced. Single-thread reproduction supplies runtime attribution;
race workers use their own explicit captures for strict reason checking.

## Race-test quality remediation

Original helper caught every AuthorizationDenied as a valid race loss, so A/B/D/E could pass
when disablement always failed for unrelated privileges. It now rethrows unexpected denials.
Only E's precise inactive-subject eligibility reason and concurrent bootstrap's precise
initialized-installation denial are allowlisted at their call sites. Database permission
denial is never allowed. Constraint failures must be the exact application continuity reason
or an allowlisted database continuity stage; concurrency translations must carry actual
40001/40P01 diagnostic evidence. Other infrastructure/constraint failures fail the test.

A/B/D/E independently exercise each competing authorized operation through its final
commit boundary, with only final commit intercepted to roll back the preflight probe. A
privilege failure in either operation fails the precondition. C independently exercises
disablement; its shared-role permission removal is already invalid alone and must deny.
Bounded concurrent barriers and final authoritative coverage checks remain intact. These
tests still do not exhaust every internal SQL interleaving or establish deadlock freedom.

## Regression and audit-boundary coverage

Original positive/last-admin, legacy guard, platform initial-admin, foreign scope and all
bootstrap assertions remain. Three new PostgreSQL tests cover the actual restricted-role
helper dependency plus successful authorized disablement, unauthorized runtime capability
invocation (42501), and missing authority/stale version with no Identity mutation.

Audit rollback now creates a real session, observes disabled principal state **inside the
audit stage**, demands that stage was reached, rejects the audit, and verifies independent
Principal/session reads remain active/unrevoked after rollback. A successful retry must
persist session revocation. An early AuthorizationDenied cannot satisfy the audit test.

Six new offline tests validate allowlisted diagnostics/no secret disclosure, default-off/
nested capture, unchanged public sanitization, explicit guard categorization, one-statement
narrow migration and rejection of unrelated race errors. Runner supports explicit discovered
method selection, optional diagnostics, unique benchmark destinations and no evidence overwrite.

## Actual offline validation and remaining database execution

Final remediation offline execution: **177 passed, 0 failures/errors/skips**, consisting
of the prior171 plus6 new diagnostic/race-helper tests. pip check, import boundaries,
Ruff lint/format and Mypy all exited0. Final command/exit outputs are in
[remediation checks](../slice-04-1-remediation-check-results.json); the latest fresh offline
result referenced there is authoritative. Ruff/Mypy/import/pip/Foundation are executed
offline and must not be interpreted as PostgreSQL proof.
Foundation initially reported two missing links because its referenced check/inventory
evidence had not yet been written. After writing those files, the unchanged validator's
[fresh recheck](../slice-04-1-remediation-final-foundation-recheck.json) passed with
zero errors/warnings and both JSON Schema/OpenAPI checks required. The initial result
and recheck are both retained rather than hiding that execution-order failure.

**New corrective migration, diagnostics, actual grants, audit/session rollback, hardened
race tests and complete bootstrap regressions remain unexecuted by the agent.** Expected
suite discovery is20 coordination and283 combined after additions, not an actual pass count.
Use the [exact user handoff](slice-04-1-remediation-handoff.md); collect diagnostics first.
All original failed reports and benchmarks are protected by a pre-remediation hash inventory.
Created/modified files and final preservation comparison are recorded in the separate
[change inventory](../slice-04-1-remediation-change-inventory.json).

## Remaining blockers and readiness

Slice04.1 is not declared fully validated. Required next evidence: matching pre-correction
diagnostic, new/repeat migration success with preserved data, restricted-role positive and
negative tests, audit-stage rollback, all original/new PostgreSQL and combined tests with
zero errors/failures/unexpected skips, and new Foundation output. Unexpected diagnosis
requires review rather than broader grants. No new dependencies or subsystem are introduced.

VAL-006/013/016/017 remain open; ADR-060 remains Proposed. Real operator authorization,
durable audit, production Policy Engine/PEPs and deployment approval remain unavailable.
Production stays disabled. Slice05/P1-009/P1-010 are not started; commit/push remain user-only.
