# Open Issues And Validation

## IAM-P01-H08-018 - Browser login-form RCA, frontend contract remediation and Targeted Live Browser validation; offline validated pending targeted live Browser validation

[Confirmed login-form RCA, full journey contract matrix, remediation,
enhanced diagnostics, targeted Owner runner, orchestration harness and Owner
commands](acc01-iam-p01-h08-018-handoff.md).
H08/017 candidate
`118b03804b0614045acf913ef38ccc0eb8283364e5d806c507cf9fa854f86ef9`
completed fresh full Owner validation through all nine source gates,
Preflight, Prepare, AuthorizationCatalog, SQLRegression, AuditReview, full
PostgreSQL, Start, DurableHTTP, Restart and RestartValidation, then failed
Browser before Seal at `journey.login-form` with zero completed checks (run
`nexus-val-49398973d03144cf97312d6dd53da0a3`, preserved parent not accessed).
Confirmed orchestration root cause: no `-ConsoleDirectory` was supplied, the
runtime state recorded `consoleDirectory: null`, `iam_p01_isolated_runtime_app.py`
skipped `ProductConsole`, and the backend-only FastAPI app answered `/login`
with a JSON 404; the pre-H08/018 navigation helper accepted the JSON document
as navigation and waited for login selectors that could not exist. The failed
run is now in `PRESERVED_RUNS`; H08/017 manifest archive
`docs/acc01-iam-p01-h08-017-source-delta.json` and 16 pre-H08/018 snapshots are
preserved/pinned. Full contract audit confirmed validator defects in
`seven-sections` (counted sidebar plus IAM nav buttons), create-dialog input
indexing (two SearchableSelect combobox inputs shifted the password field),
login/create readiness races, missing HTTP/content-type/route checks, the
over-broad `shell-six-groups-twenty-three-entries` assertion and missing
readiness waits; the product login route/selectors and 6-group/23-entry shell
match actual Frontend source. `scripts/iam-p01-browser-validation.mjs` now
records bounded sanitized navigation/HTTP/content-type/route/readiness/selector/
asset/JS diagnostics; full Owner validation now requires/defaults to
`apps/web-console/dist` and verifies runtime state; isolated-owner Browser
refuses backend-only runtimes. `scripts/iam-p01-h08-browser-targeted-owner.ps1`
implements the requested fresh-target targeted Browser workflow (source gates,
fresh parent/pinned image, Prepare, catalog/SQL/Audit prerequisites, fresh hash
approvals, Frontend build/serving identity, Start, separate backend/frontend
readiness, real Browser suite, exact 8-check inventory/predicate validation,
`iam-p01-h08-targeted-browser-validation-v1` evidence) without running
unrelated full PostgreSQL/DurableHTTP/restart stages and without substituting
for Full Owner validation, upgrade validation, Seal or engineering acceptance.
Foundation validator baseline commit 9ce8e894 passes; current failures are
classified in the handoff (historical snapshot relative links introduced by
H08 preservation, historical H05 duplicate JSON property, and earlier IAM P01
schema/OpenAPI inventory debt; unresolved foundation debt blocks final
engineering acceptance until Owner disposition). Migration SQL
`acc01_001`-`acc01_008` (including `acc01_008` SHA-256
`75dc104f0e7c790b16962affc503b55958f7b51c133e26b182868a3d3a7e400f`), grants,
ACLs, RLS, SECURITY DEFINER boundaries, IAM/Audit logic and H08/017 evidence
are unchanged. Offline regressions/gates pass; real targeted Browser validation
was NOT executed. Gate A BLOCKED; Production DISABLED; Engineering NOT
ACCEPTED.

## IAM-P01-H08-017 - Browser validation stdin lifecycle and orchestration remediation; offline validated pending Owner Browser/full validation (superseded by H08/018)

[Confirmed RCA, minimal Browser-boundary remediation, credential/redaction
analysis, synthetic orchestration harness and Owner commands](acc01-iam-p01-h08-017-handoff.md).
H08/016 candidate
`c8398d088d11328273653157d920e3683518d54617bf811c2e386743a321278f` passed the
targeted PostgreSQL run 9/9 scenarios and 20/20 checks, and its fresh full
Owner validation passed all nine source gates, Preflight, Prepare,
AuthorizationCatalog, SQLRegression, AuditReview, full PostgreSQL, Start,
DurableHTTP, Restart and RestartValidation, then failed Browser before Seal.
Failed full run `nexus-val-945ffd4aec9e417393d6092456e339f5` and its private
parent remain preserved and are denylisted; H08/016 successful/failed evidence
was not modified or reused. Confirmed root cause `H08-017-RCA-001`: the
pre-H08/017 `scripts/iam-p01-browser-validation.mjs` line 27 called
`process.stdin.destroy()` on the newline-terminated PowerShell pipeline
credential, while line 24-30 resolved only on stdin `end`; destroy emits
`close`, leaving an unsettled top-level await (Node exit 13). The input had
actually reached Node and the Browser journey was never reached, so browser
executable compatibility is not the cause. New
`scripts/iam-p01-browser-input.mjs` explicitly settles success/EOF/empty/
malformed/cancellation/error/timeout cases without credential echo; the
Browser validator, Owner runner, isolated owner and output-contract now bind
run/candidate metadata, capture Node stdout/stderr separately, emit bounded
sanitized Browser diagnostics/classification/check IDs and register failed
stage evidence without masking the primary exit code. Migrations
`acc01_001`-`acc01_008` (including `acc01_008` at
`75dc104f0e7c790b16962affc503b55958f7b51c133e26b182868a3d3a7e400f`), grants,
RLS/policies, SECURITY DEFINER boundaries, IAM/Audit/persistence/restart
behavior and H08/016 evidence are preserved. Final manifest schema
`iam-p01-h08-017-source-v1`, status
`IAM-P01-H08-017_OFFLINE_VALIDATED_PENDING_OWNER_BROWSER_AND_FULL_VALIDATION`,
222 paths; H08/016 manifest archive
`c8398d088d11328273653157d920e3683518d54617bf811c2e386743a321278f` and 13
pre-H08/017 snapshots are pinned. Offline regressions and frozen-base gates
passed; real Browser journey/full Owner validation was NOT executed. Gate A
BLOCKED; Production DISABLED; Engineering NOT ACCEPTED.

## IAM-P01-H08-016 - PostgreSQL `subject_is_managed` authorization defect, diagnostics and failed-stage evidence; offline validated pending runtime (superseded by H08/017)

[Confirmed RCA, minimal narrow grant, diagnostics/evidence fixes, tests and
Owner commands](acc01-iam-p01-h08-016-handoff.md).
Owner's H08/015 candidate
`f39cd291318d6214317d698a96b8ea9132cb3557764acae66f3cf4ce5d8cfa4b` passed all
nine offline source gates, Preflight, Prepare, AuthorizationCatalog,
SQLRegression and AuditReview, then failed PostgreSQL at check 19/20
`application.identity-update-preferences` with `SQLSTATE 42501`,
`failureClassification=authorization_denied`,
`failureOriginLayer=persistence-translation`, `dependencyComponentId=eaag_persistence.repositories`,
`contractId=owned-persistence`, `deniedObject=null`, `functionContext=[]` and
`transactionOutcome=unknown` after the fixture-init transaction committed.
Confirmed source/evidence root cause `H08-016-RCA-001`:
`identity.managed_disable_guard()` is a `SECURITY INVOKER` BEFORE UPDATE trigger
on `identity.principals`; its condition references
`governance.subject_is_managed(OLD.principal_id)`, whose EXECUTE was granted
only to `eaag_s03_identity` and `eaag_s041_identity_cap`, not the invoking root
`eaag_s02_owner`. PostgreSQL may evaluate the function call even when status is
unchanged (the old constraint matrix wrongly assumed short-circuit), and
PostgreSQL 17 raised `42501`; `database_call` translated it to
`AuthorizationDenied` while raw denied object/function context was lost.
The unaccepted `acc01_008` successor now adds only
`GRANT EXECUTE ON FUNCTION governance.subject_is_managed(text) TO eaag_s02_owner`,
with an exact postcondition and source contract; no PUBLIC/runtime/table grant,
RLS or guard predicate changed. `acc01_001`-`acc01_007` remain byte-identical
(`acc01_006` `62eb5dc2be0b02fa2c17438c54625f7004de94814e56d451774934afb38407f1`).
Diagnostics now preserve raw-derived `deniedObject`, `functionContext`,
`authorizationBoundaryId`, `rejectionCategory`, confirmed/inferred origin and
split fixture/application transaction outcomes through closed allowlists;
failed-run stage evidence now records evidence directories, report/diagnostic
hashes and explicit missing-evidence flags without polluting strict JSON
stdout. The reusable Owner-only integration harness
(`scripts/iam_p01_h08_live_harness.py`) is genuinely executable in targeted and
full live modes as well as static-only validation; the reusable Owner runner
`scripts/iam-p01-h08-targeted-owner.ps1` wraps the manifest/source gates, fresh
target preparation, catalog/SQL predicates, fresh approvals, targeted harness
and evidence registration on success/failure. Targeted live execution was not
performed. Failed H08/015 run
`nexus-val-16756fc1113e4ac29e41eb43fcb8fe90` is in `PRESERVED_RUNS`; exact
H08/015 manifest archive and 19 pre-H08/016 snapshots are preserved/pinned.
Offline tests/gates and final candidate hash are recorded in the handoff and
final report. No Docker, live PostgreSQL, SQL, migration, runtime, browser or
preserved target was accessed or executed. Gate A BLOCKED; Production
DISABLED; Engineering NOT ACCEPTED.

## IAM-P01-H08-015 - PostgreSQL preferences precedence defect, diagnostics and downstream review; offline validated pending runtime (superseded by H08/016)

[Confirmed RCA, minimal successor correction, diagnostics, downstream review,
tests and Owner command](acc01-iam-p01-h08-015-handoff.md).
Owner's H08/014 candidate
`86fe0bad6a18e2756d4125712fd556a27ef92d5aae02d9ade419e25000f090d2` passed all
nine offline source gates, Preflight, Prepare, AuthorizationCatalog,
SQLRegression and AuditReview, then failed PostgreSQL at completed-check 19/20
with `application.identity-update-preferences`,
`failureClassification=dependency_unavailable`, `sqlstate=null`,
`observedOutcomeCategory=exception`, `transactionOutcome=unknown` and fixture
init committed. Confirmed source/evidence root cause `H08-015-RCA-001`: frozen
`acc01_006` `governance.iam_p01_execute` parsed
`p_command->'preferences' - ARRAY['locale','timezone']` as
`p_command -> ('preferences' - ARRAY[...])` because PostgreSQL binds binary `-`
tighter than `->`; the unknown literal array subtraction raises
`22P02`/`42883` raw `DBAPIError`, which `database_call` translated without
preserving SQLSTATE. The unaccepted `acc01_008` successor now replaces only
that function body with the parenthesized expression via `CREATE OR REPLACE`
(owner/ACL/`search_path`/all other body lines unchanged; frozen
`acc01_001`-`acc01_007` byte-identical). `database_call` preserves safe
structured metadata and `iam-p01-pg-validation-diagnostics-v1` adds compatible
component/contract/operation/origin/category/cause-chain/recovered-SQLSTATE and
transaction-confirmed-vs-indeterminate fields with closed allowlists and no raw
secrets/SQL/parameters/rows. All downstream behavioral paths were reviewed with
no additional confirmed defect. Failed H08/014 run
`nexus-val-74e789dd49884f4e964a03cb81fe2ac6` is in `PRESERVED_RUNS`; exact
H08/014 manifest archive and pre-H08/015 snapshots are preserved/pinned. Offline
tests/gates and final candidate hash are recorded in the handoff and final
report. No Docker, live PostgreSQL, SQL, migration, runtime, browser or
preserved target was executed. Gate A BLOCKED; Production DISABLED;
Engineering NOT ACCEPTED.

## IAM-P01-H08-014 - PostgreSQL unique-violation RCA and diagnostics; offline validated pending runtime (superseded by H08/015)

[Confirmed RCA, behavioral review matrix, diagnostics schema, tests and Owner
command](acc01-iam-p01-h08-014-handoff.md).
Owner's H08/013 candidate
`8a0e3f488ffa13c1eff6d43e2de5ba9e4b5a08eef06d8f5d2896b8fe92324825` passed all
nine source gates, Preflight, Prepare, AuthorizationCatalog, SQLRegression and
AuditReview, then failed PostgreSQL with `sqlstate=23505`,
`deniedObject=null`, `functionContext=[]`, `outcome=not_started`. Confirmed
source/evidence root cause: validator fixture `run_application_scenarios`
reused the same `workspace_id` values in a second organization, violating
`organization.workspaces` `workspace_id PRIMARY KEY` (`workspaces_pkey`; the
schema also keeps `workspace_scoped_key UNIQUE (organization_id, workspace_id)`).
This is a validator fixture defect, not a product or migration defect. Fixtures
now use distinct organization-owned workspace IDs via `workspace_fixture_plan`;
migrations 001–007 and all product constraints/RLS/ACL/authorization semantics
are preserved. Versioned sanitized diagnostics
(`iam-p01-pg-validation-diagnostics-v1`) now record stable check/phase IDs,
allowlisted schema/table/constraint identifiers, SQLSTATE/failure class,
expected/observed outcome, completed/failed checks, confirmed rollback vs
unknown transaction outcome, candidate/run/revision and redaction limits, and
are persisted on failure beside validator output and in captured stderr without
masking the primary failure. Failed H08/013 run
`nexus-val-46b252d83ee541b2ad6a6ca16b03dac8` is in `PRESERVED_RUNS`; H08/013
manifest and pre-H08/014 snapshots are archived/pinned. Offline tests/gates are
recorded in the handoff and final report. No Docker, PostgreSQL, SQL, runtime
or target was executed. Gate A BLOCKED; Production DISABLED; Engineering NOT
ACCEPTED.

## IAM-P01-H08-013 - orchestration invocation closure; offline validated pending runtime (superseded by H08/014)

[Confirmed invocation/depth evidence, full orchestration review, harness and
Owner command](acc01-iam-p01-h08-013-handoff.md).
Owner's H08/012 candidate `754e78fda7b7372a9f380fbbc6c17d70fd727f00b9819b749d114446b1e23a15`
passed Source gates, Prepare, AuthorizationCatalog (output contract worked),
SQLRegression (six checks), AuditReview (78 policy rows checked; chain verified)
and Owner approval entry, then failed at PostgreSQL. The exact cause was
`Invoke-RunnerStage` invoking `acc01-iam-p01-owner-validation.ps1` through
PowerShell array splatting (`& $runner @Arguments`), which passed the literal
`-OwnerRun` token as the first positional parameter `Stage`, failing the runner
ValidateSet before any PostgreSQL behavioral assertion or database connection.
The forwarding uses a shared ProcessStartInfo helper with an explicit
command-line vector; a production argument builder is exercised by an
end-to-end offline PowerShell orchestration harness for fresh/upgrade flows.
The observed PowerShell JSON depth warning was also confirmed: `authorization-contracts.json`
was serialized with `ConvertTo-Json -Depth 12` and contains two literal
`"System.Object[]"` depth truncations; orchestrator JSON evidence files are now
written verbatim from the strict-validated stdout. Failed H08/012 run
`nexus-val-34cc949f1d354b9c9dbadff676fc2e1a` added to `PRESERVED_RUNS`;
H08/012 manifest/snapshots archived. Gate A BLOCKED; Production DISABLED;
Engineering NOT ACCEPTED.

## IAM-P01-H08-012 — PowerShell output-contract remediation; superseded by H08/013

[H08/012 output-contract handoff, offline reproduction, modified files and
Owner command](acc01-iam-p01-h08-012-handoff.md).
Owner's H08/011 candidate `db9c96335b7061a66af9bba1df6bb40590eea87d8fb6724bd2542947d4b48666`
passed SourceIntegrity, Preservation, eight other offline gates, AuthorizationContracts,
Preflight and Prepare (all three preparation transactions committed; revision
acc01_008) and the isolated AuthorizationCatalog stage (exit 0; diagnostics file
`authorization-catalog-diagnostics.json` SHA-256 `4fea4b3552e24c9504669d7ac99d2dbfc159e857c215894144b7fee7fdfc0e75`
shows a passed attempt with matching ACL/policy/edge checks including the
H08/010 root session-projection grants). The orchestrator then failed parsing
captured JSON at `iam-p01-h08-012` root-cause line 212 because the isolated
wrapper's human-readable `AuthorizationCatalog diagnostics: ...` line (written
with `Write-Host`) entered nested child stdout and, via `2>&1`, contaminated
`$authorization.Output`. The reproduction, exact propagation chain, minimal
remediation (dedicated stdout/stderr capture helper, strict single-JSON parser,
stderr diagnostics, preserved binding predicates), preventive review matrix and
executable synthetic PowerShell subprocess regressions are recorded in the
handoff. The failed H08/011 isolated run
`nexus-val-40fd9436803d477bb6a26df99d36661d` is added to the preserved-run
denylist; the H08/011 manifest and pre-fix source snapshots are archived. No
migration SQL, grants, RLS, function bodies or authorization predicates were
changed. No Docker, live PostgreSQL, SQL, migration, runtime, browser or auth
runtime stage was executed. Gate A BLOCKED; Production DISABLED; Engineering NOT
ACCEPTED.

## IAM-P01-H08-011 — offline regression closure; superseded by H08/012 output-contract validation

[Offline validation handoff, root causes, command/evidence inventory](acc01-iam-p01-h08-011-handoff.md).
Owner's H08/010 Application stage (candidate
`91a485677bfdcddaf25a0bb3107228f8b034fc55d505d74ca490429f973b2cb3`) passed
SourceIntegrity and Preservation, then failed the
`h08-successor-and-policy-contracts` group: 76 tests ran, 71 passed, 2 failures,
3 errors. Root causes were verified against the unchanged source and fixtures:
DEF-001 the binding-failure test did not capture the deliberately raised
`ValidationRejected("008-new-current-run-required")` (fail-closed behavior and
persisted diagnostics were correct); DEF-002/003 the `CatalogConnection` body
fixture returned precomputed digest strings from `prosrc` while the production
body review hashes raw `prosrc` text (the real validator comparison is exact and
correct); DEF-004 the signature test regex matched across adjacent Python string
literals, yielding `timestamptz,""text,...` from raw source instead of the
correct concatenated runtime string; DEF-005 the diagnostic `guarded()` wrapper
never recorded successful sub-stage completion (`H08-010-ACL-000` absent), a
diagnostic-implementation defect fixed by calling `tracker.passed()` on return;
the test counts were updated for the exact completion inventory. No permission,
SQL, body-verification or fail-open change was made. Under this task's explicit
Owner authorization, the five targeted tests and all nine offline Application
groups were then executed, followed by the verified offline source gates; all
results are recorded in the handoff. No Docker, live PostgreSQL, SQL, migration,
runtime, browser, recovery or cleanup operation was executed. Candidate manifest
records `testsExecuted: true`, `offlineValidationExecuted: true`,
`runtimeValidationExecuted: false`. Runtime validation, Gate A (BLOCKED),
Production (DISABLED) and engineering acceptance (NOT ACCEPTED) remain Owner
decisions. H08/011 is a task identifier; database revision remains `acc01_008`.

## IAM-P01-H08-010 — root session-projection grants; superseded by H08/011 offline validation

[Confirmed RCA, changed files, pipeline review matrix and next Owner command](acc01-iam-p01-h08-010-handoff.md).
The Owner-reported H08/009 candidate `3549a886304a6091c7019ce4202d2cf2cbfcc542b54c7a8c965638d3b4076bfc`
passed all eight source gates, AuthorizationContracts, Preflight and Prepare
(all three preparation transactions committed; revision acc01_008), then failed
AuthorizationCatalog with aggregate-only `ValidationRejected` output.
The confirmed origin is a genuine migration-chain defect detected correctly by
the new inherited function-edge contract: `eaag_s02_owner` holds EXECUTE on
neither `identity.context_session(text)` nor `identity.iam_p01_authenticate(text)`
in any pinned migration 001–008, while `identity.iam_p01_receipt`,
`identity.iam_p01_record_receipt`, `governance.iam_p01_execute`,
`governance.iam_p01_emit_audit`, `identity.iam_p01_directory` and
`identity.iam_p01_read` — all SECURITY DEFINER owned by the root — call those
projections as their definer. The H08/009 failure predicate was the
`has_function_privilege('eaag_s02_owner','identity.context_session(text)','EXECUTE')`
conjunct of the inherited function-edge check (reason `008-inherited-function-contract`);
the earlier ACL and policy layers match on the installed 008 catalog.
The unaccepted 008 successor is amended with the two exact data-free grants and
matching postconditions; the validator adds the missing root→authenticate edge,
ACL-level supplemental rules for both grants, and structured sanitized per-check
diagnostics persisted as `authorization-catalog-diagnostics.json` in the run
directory with stable check identifiers, safe expected/observed values and
hashes; both PowerShell wrappers capture the diagnostics path and integrity hash
before terminating and the Seal allowlist covers the file. The historical
AuditReview capability signature was re-verified exactly (16 arguments) and a
regression now pins it. The failed H08/009 candidate manifest and the pre-amendment
008 SQL and validator sources are archived under their original hashes; the
failed run is denylisted and its evidence preserved (only the two non-secret
report files were read). New source-derived fake-port regressions reproduce the
H08/009 failure through the archived 009 validator against a model parsed from
the migration chain, and exercise the fixed chain, diagnostics, drift, denial,
binding and read-only behavior. No tests, validators, SQL, Docker, runtime,
recovery or cleanup were executed. Live ACL/RLS/MVCC/behavioral validation and
engineering acceptance remain Owner items. H08/010 is a task identifier; the
database revision remains `acc01_008`. Gate A BLOCKED; Production DISABLED;
Engineering NOT ACCEPTED.

## IAM-P01-H08-009 — catalog representation correction; superseded validation direction

[Historical H08/009 handoff](acc01-iam-p01-h08-009-handoff.md). The NULLIF
deparsed-representation correction is preserved in the current candidate. The
H08/009 validation direction (fresh prepare through AuthorizationCatalog) was
executed by the Owner and failed at AuthorizationCatalog; the outcome and the
completed root-cause analysis above supersede the earlier pending-validation
framing. The failed run and cycle evidence are preserved; do not retry or
continue them. The original H08/009 record is retained verbatim in the
historical handoff document; only the two authorized non-secret JSON diagnostics
were read, and no execution was performed by the assistant in either cycle.

## ACC-01-IAM-P01-H08 — consolidated 008 source; Owner validation outstanding

The [008 handoff](acc01-iam-p01-h08-008-handoff.md) supersedes the earlier 007-only
installation/readiness direction below. Owner-authorized source repairs four
confirmed dependencies using exact helper grants, the existing owning workspace
projection, and an Audit-owned per-organization MVCC write-conflict fence with
an additive block-write trigger. Frozen 006/007 and historical diagnostic sources
remain preserved. Fresh 008, real 007→008 and 006→007→008 validation use new
isolated targets only. Catalog and body comparisons are not behavioral acceptance.
The canonical wrapper records source gates, authorization contracts, preparation,
SQL regressions, explicit independent Audit-body/capacity approval, protected
application regressions and selected runtime/restart/Browser/sealing stages.
No tests, validators, SQL, Docker, migrations or runtime operations have been
executed by the assistant for this consolidated remediation. Owner execution,
mixed-isolation behavior, fresh/upgrade evidence and acceptance remain unverified.
Historical log/frame/preparation attribution remains unresolved.
Gate A BLOCKED; Production DISABLED.

## ACC-01-IAM-P01-H08 — consolidated permission successor pending Owner validation

[H08 handoff and permission matrix](acc01-iam-p01-h08-handoff.md). Owner confirms
READ_ONLY_EVIDENCE_COMPLETE/CATALOG_PROVEN_ROW_POLICY_MISMATCH: historical
Audit writer INSERT excludes role-assignment/principal-change/authorization-denied,
while H07 namespace correction is present. Required activity EXECUTE gap is
independently proven and reachable through Identity root. Additive pinned 007
preserves historical policies and 006 bytes, admits exact role/action/type/row
combinations and keeps activity private to the NOLOGIN root. Source/port,
read-only SQL predicate and actual protected functional/rollback regressions
authored, not executed. Fresh install/readiness require 007; isolated 006->007
port refuses all failed targets and owns no commit. All prior deployments and
manifests preserved. No historical backend-stack attribution claimed.
Gate A BLOCKED; Production DISABLED; Owner validation/acceptance pending.

## ACC-01-IAM-P01-H07 — enrollment permission successor pending Owner validation

[H07 corrective handoff](acc01-iam-p01-h07-handoff.md). Owner reports H06 source/
boundary/static checks passed, schema and fixtures committed, enrollment rolled
back with 42501. Source identifies missing Audit namespace USAGE for effective
NOLOGIN enrollment root eaag_s02_owner, before the private Audit writer call.
Minimal USAGE grant plus early catalog envelope guard authored; no runtime table
grant, role membership, permissive policy or RLS weakening. Corrected SQLRegression
to honor historical Audit enabled-RLS/nonowner-writer versus Organization FORCE-RLS.
Authorized/unauthorized, cross-tenant denied-and-audited and post-authority Audit
failure atomic rollback regression sources authored, not executed.
Both failed environments and H05/H06 manifests/evidence preserved. Optional one
read-only original-H06 inspector supplied; no further diagnostic-only cycle or
in-place retry required. Actual H07 permissions/runtime acceptance remains Owner
execution pending. Gate A BLOCKED; Production DISABLED.

## ACC-01-IAM-P01-H06 — corrective successor pending Owner validation

[Corrective H06 handoff](acc01-iam-p01-h06-handoff.md). Owner explicitly authorized
correction of independently confirmed defects without exact historical statement
matching. Unaccepted 006 CASE boundaries, variable/record ambiguity, ancestor
eligibility, owning NOLOGIN Audit/Organization capabilities and transaction-local
FORCE-RLS selection corrected without broad policies or runtime table grants.
Authenticated Identity history executor, operation diagnostics, transaction-aware
checkpoints, guarded partial cleanup/recovery and JSON absence semantics authored.
Source/fake-port and independent READ-ONLY PostgreSQL parser/capability regressions
authored, not executed. Earlier investigation hold below is historical; H05 target
and evidence remain preserved. Probable historical cause is not definitive
attribution. Source complete pending Owner validation; Gate A BLOCKED; Production
DISABLED. No retained acc01_005 access, tests, Docker/SQL, cleanup or Git writes
were performed by the assistant.

## ACC-01-IAM-P01-H06 — preparation attribution and capability review hold

[Source investigation and single guarded Owner diagnostic](acc01-iam-p01-h06-investigation.md).
The 006 unparenthesized CASE-in-IF parser defect is confirmed from PostgreSQL
17.7 source and matches the reported offset boundary; exact logged-statement
attribution is not established by the previous empty-array diagnostic.
Complete four-candidate/001–006 textual review also found downstream Audit
executor/login incompatibility, ambiguous update variables, incorrect
non-root workspace eligibility and a FORCE-RLS/security-definer capability
composition conflict. No permissive RLS/grant changes are authorized.
Preserve the failed H05 isolated run, H05 manifest and all frozen migrations;
no Prepare retry or Cleanup yet. Explicit-stage read-only diagnostic and offline
regressions authored, not executed. H06 source-complete status is not claimed.
Gate A BLOCKED; Production DISABLED.

## Runtime guard H01-R01 — full-context readiness pending Owner execution

[Bounded handoff](acc01-org-runtime-guard-h01-r01.md). Owner verified actual
readiness helpers independently pass; the full-stage shape rejection remains
unconfirmed. Success previously left a stale readiness-shape operation, and
multiple distinct contracts shared it. Separate attributable codes/bounded
metadata and a read-only full DurableHTTP-context entry point are authored.
No image/runtime-input change, rebuild, migration, isolated rerun or reset.
Historical evidence preserved; new source/readiness/remaining acceptance are
Owner-only. Gate A BLOCKED; Production DISABLED.

## ACC-01-ORG-RUNTIME-GUARD-H01 — specific guard diagnostics pending Owner validation

[Handoff and evidence continuity](acc01-org-runtime-guard-h01.md).
Owner reports 704 successful backend executions, Console, isolated parity and
cleanup, retained migration/verification and runtime deployment completed.
DurableHTTP's generic runtime-app-inspect rejection remains unexplained despite
independently valid Docker/readiness facts. Split condition/readiness diagnostics,
strict helper output contracts and cached environment parity are authored;
no original root cause is asserted. No runtime fingerprint inputs changed;
preserve the existing image/container and historical candidate-bound evidence.
Focused/new source and remaining DurableHTTP/Restart/Browser validation are
Owner-only. Gate A BLOCKED; Production DISABLED.

## H02-R02 — isolated predecessor installer compatibility and diagnostics

[Comprehensive R02 handoff](acc01-org-ux-r02-r05-h02-r02.md).
Confirmed eleven-column postcondition versus twelve expected values and missing
validation-writer CHECK helper EXECUTE grants corrected without changing frozen
SQL or product identities. Actual reported predecessor-install cause is not
confirmed. Granular primary-preserving transaction diagnostics and independent
empty/initialized catalog observation replace reliance on schemaInstalled for
cleanup. Owner's 612/612 backend executions, Console and successful target
attestation are historical baseline evidence; new source/tests remain unexecuted.
No repeat of legacy recovery, topology redesign or retained modification.
Gate A BLOCKED; Production DISABLED.

## ACC-01-ORG-UX-R02-R05-H02-R01 — Docker connectivity pending Owner validation

Owner reports H02 source checks passed but internal-bridge PostgreSQL had empty
effective loopback publication. [R01 correction](acc01-org-ux-r02-r05-h02-r01.md)
uses a dedicated non-internal bridge (outbound NAT is possible; not an egress
sandbox), strict effective publication/topology checks and separate cleanup-only
container-local read-only SCRAM attestation for the exact failed H02 run/candidate.
No old label/candidate adoption into a new run. Ambiguous ownership stays cleanup
pending. Source/tests authored; no Docker, SQL, tests or cleanup executed by the
assistant. Gate A BLOCKED; Production DISABLED.

## ACC-01-ORG-UX-R02-R05-H02 — isolated validation pending Owner execution

`ORG-R05-H02-OWNER-AUTH-001` approves
[VAL-AD-001](../adr/VAL-AD-001-isolated-integration-validation.md), superseding
the single rollback-only transaction requirement in the historical H01 entry.
[H02 source and Owner workflow](acc01-org-ux-r02-r05-h02.md) separate disposable
committed fixtures/independent runtime probes from retained structural migration.
Source is pending Owner validation; Docker connectivity/ACLs, migration,
behavioral assertions, failure recovery and guarded disposal have not been
executed by the assistant. Unproven resource ownership remains cleanup pending;
never prune or reset to bypass it. Historical H01 trigger findings still apply
to the retained target; no fixture writes there are authorized.
Gate A BLOCKED; Production DISABLED; no engineering acceptance or future-package
implementation is implied.

## ACC-01-ORG-UX-R02-R05-H01 — blocked authorized fixture execution

`ACC-01-ORG-UX-R02-R05-H01_BLOCKED_AUTHORIZED_FIXTURE_EXECUTION`.
[Source-backed assessment and Owner stop/recovery guidance](acc01-org-ux-r02-r05-h01.md).
The effective `coordinated_writer_guard` checks authenticated `session_user`,
rejecting direct provisioner membership writes for actual principals. Existing
ACC-01 Identity and management profiles do not supply one legitimate physical
rollback-only fixture transaction with all required writes plus exact runtime
read-role probes. Migration visibility on a second connection does not make
uncommitted fixtures visible. No credential/grant/trigger/RLS alteration or
fixture commit is authorized as a workaround. No partial separated harness is
claimed implemented. Owner reports retained revision `acc01_004`; no database
operation was performed by the assistant. Gate A BLOCKED; Production DISABLED.

## ACC-01-ORG-UX-R02-R03 — ORG-R03-OWNER-AUTH-001

Bounded Organization creation response correction: minimal committed mutation
receipt, no protected post-commit resource read, no implicit creator access.
See [R03 handoff](acc01-org-ux-r02.md) and proposed ORG-AD-008.
Tests, TypeScript, contract checks and runtime confirmation remain Owner-only
and unexecuted for this candidate. No migration or migration replay is required.

Related findings, **not corrected by this authorization**:

- **R03-RESP-001:** Workspace rename/settings/lifecycle responses still call
  `workspace_result` after commit. A later authorization revocation or dependency
  failure can therefore fail response hydration after the mutation committed.
  Workspace creation already uses its authoritative mutation view instead.
  A broader response-contract correction requires separate Owner authorization.
- **R03-CLIENT-001:** The existing management client URL allowlist does not include
  `/api/v1/reference-data/timezones`, although the R02 catalogue client requests
  that path. This unrelated R02 client boundary mismatch was found by static
  review, not runtime execution. It is reported without silently extending this
  Organization mutation-response correction.

## ACC-01-ORG-UX-R02 source candidate — 2026-12-20

`ACC-01-ORG-UX-R02_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION`.
[Source architecture, acceptance mapping, complete inventory and Owner sequence](acc01-org-ux-r02.md).
Timezone/reference metadata, searchable selectors, policy JSON assistance,
minimal authorized principal discovery, bounded expansion and inline creation
have source/test deliverables. New additive `acc01_005` is separately guarded;
the validated `acc01_003`/`acc01_004` identities and historical evidence are
unchanged. PostgreSQL/Memory parity and date-specific offset checks are authored
as rollback-only fixtures. All executable/visual/runtime results remain pending
Owner execution; supported timezone-rule environment parity is unverified.
No production authority, acceptance claim, general management capability,
new dependency acquisition or Git publication follows from source completion.

## Current ACC-01 bounded closure — 2026-12-19

**ACC-01_ENGINEERING_ACCEPTED; ACC-01_OWNER_RUNTIME_VALIDATED;
ACC-01_MEMBERSHIP_UPGRADE_VALIDATED; ACC-01_PENDING_GIT_PUBLICATION;
ACC-01-UI_NOT_STARTED.**
[Acceptance record](acc01-owner-engineering-acceptance.md) reconciles candidate
`6ac3da9064f4916c73393ba716cf3a85b9b7ca02c4645618e6d044975d25a1d9`:
358 source tests, Foundation zero errors/warnings, acc01_002 ACL evidence,
291 matching runtime inputs, and 38/10/3/10 passed journey/restart/outage/recovery
steps. ACC01-DB-001, ACC01-DEPLOY-001 and the membership discovery blocker are
closed within this tested scope. Earlier open/pending entries below are history.
Full FP005/A01-A55, fresh-install proof, UI and enterprise-hardening obligations
remain separate. No VAL gate or production authority is advanced.

## ACC-01 / H05 R01 implementation candidate

**Membership ACL source correction prepared:** subsequent Owner ACL inspection
confirmed the precise missing `eaag_s03_identity` EXECUTE privilege. Additive
acc01_002, explicit `Continue -UpgradeMembership`, fresh-install integration,
readiness and diagnostic corrections are prepared. Original migrations and
install evidence remain preserved. Deployed upgrade and remaining durable
journey proof are pending Owner execution; the older investigation below is
historical context, not a claim that the ACL cause remains unidentified.

**Durable discovery blocker OPEN:** Owner confirmed 352 source passes, Foundation
success, matching 291 runtime inputs and two organization-create HTTP 201 responses
for candidate `40e9b5a9441da84e6a72f887a7ca1fd6d2455516d024b5f7115534aa896aa951`.
Post-create discovery returned canonical 404; the precise live origin is not
established. Correlated allowlisted projection-stage diagnostics, typed absent-
membership candidates and consistent probe step counts are prepared for Owner
Continue. Preserve both organizations and all existing target/evidence state.
See the handoff's durable discovery investigation; no migration/privilege change
or UI work is authorized by this source correction.

**ACC-01_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION** (source only; **NOT_EXECUTED**).
Owner authorized ACC-01-R01 resolution of ACC01-DB-001 and ACC01-DEPLOY-001.
Both blockers are **RESOLVED AT SOURCE LEVEL**; runtime, build, dependency,
Docker, database, migration and test execution remain exclusively Owner work.
See [exact implementation, security contracts and Owner handoff](acc01-implementation-handoff.md)
and [changed-file delta](../acc01-source-delta.json).

- **ACC01-DB-001 RESOLVED IN SOURCE:** additive owning read capabilities
  (`deployments/local/acc01/migrations/acc01_001_runtime_reads.sql`), concrete
  `PostgreSQLManagementStore`, trusted operator-host issuer integration over the
  existing bound SERIALIZABLE execution Audit path, additive task-owned demo
  target attestation and same-origin durable CLI. Historical migrations,
  verifiers, private primitives and rollback-only UoW are unchanged and not
  granted to runtime roles.
- **ACC01-DEPLOY-001 RESOLVED IN SOURCE:** Linux CPython 3.12 dependency locks,
  multi-stage Dockerfile, durable default Compose topology (PostgreSQL + app),
  guarded fresh `migrate` and interactive `bootstrap` profiles, persistent
  task-owned volume, external secret files, nonroot/read-only containers,
  Linux host-network loopback guards, Docker/volume/cluster attestation script
  and consolidated Owner validation script. Default demo uses PostgreSQL, not
  Memory plus an unused database.
- **Exact Owner validation command:**
  `.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage All -ConfigFile '<external Owner config>' -Python '<Owner interpreter>'`
  after preparing fresh external task config/secrets/image digests. Recovery
  stages: `SourceContracts`, `MemoryHTTP`, `Console`, `Fresh`, `DurableHTTP`,
  `Restart`, `Continue`.
- **Durable probe/continuation correction (source only):** probe interactive
  password CR/LF normalization, canonical login/cookie contract validation,
  dotted-step-safe sanitized evidence tokens, resumable task-bound partial-journey
  reconciliation with checkpoint/conflict guards, and outage-failure restoration
  of the verified task-owned PostgreSQL container are implemented.
- **Remaining Owner blocker source corrections (source only):** the durable
  organization-create HTTP 500 root cause was the SQLAlchemy autobegin triggered
  by `exec_driver_sql` advisory-lock acquisition before switching the management
  connection to SERIALIZABLE; the lock now uses a raw DBAPI cursor while
  AUTOCOMMIT before SERIALIZABLE configuration, preserving cleanup/error
  boundaries and existing migrations/privileges. Backend diagnostics are limited
  to request correlation ID, stable operation/stage IDs, allowlisted category,
  safe SQLSTATE, transaction outcome and cleanup classification via
  `acc01_diagnostics.py`. Deterministic runtime-input fingerprinting is wired into
  Docker image labels, `Continue` verifies SourceContracts report/JUnit/Foundation
  status and candidate identity plus image/container runtime identity, rebuilds or
  recreates only the app when runtime inputs change, and resumes
  DurableHTTP/Restart/outage with sanitized probe evidence status checks. Owner
  execution of `SourceContracts` and bounded `Continue` remains pending.

Owner execution and evidence reconciliation remain pending: source/static
checks, dependency lock installation, Docker build/start, fresh guarded
migration, bootstrap, durable HTTP journey, isolation/revocation/stale denial,
mandatory Audit rollback coverage, app/PostgreSQL restart durability, outage
fail-closed/no-fallback, console build and A01–A55 acceptance are not PASS.
Existing A01–A55, mandatory security, FP004 independent tests, capacity
obligations and historical evidence remain authoritative. Gate A BLOCKED;
Production DISABLED; no staging/commit/push performed. Prior sections below
remain preserved historical records.

## Current S06/H04 bounded Owner acceptance

**FP005-S06-H04-R05_OWNER_VALIDATION_ACCEPTED**;
**FP005-S06-H04_BOUNDED_ENGINEERING_ACCEPTED**;
**FP005-S06_BOUNDED_ENGINEERING_ACCEPTED**.
[Acceptance register](fp-005-s06-h04-owner-engineering-acceptance.md) binds actual
Owner SECURITY/A/C evidence to immutable candidate `15bbf0f0cc680dfd32ca4c82cac998d7a5c3ae822e0d52e845c94b0de490e57f`.
1528 successful executions (not unique), zero failures, 19 skips, two existing
warnings. R05-B017-01..05 remain OPEN authorized historical debts: five raw
findings / five accepted / zero unexpected; rawRuffClean=false.
Fresh reconstruction, independent final FP005/FP004/capacity obligations,
separate current reconciliation artifact availability, durable external evidence
archival and validation of the documentation overlay remain explicit limitations.
PENDING_OWNER_PUBLICATION; Gate A BLOCKED; Production DISABLED;
S07/S08/FP006 NOT_STARTED. The older checkpoints below are preserved history,
not current acceptance classifications.

## H04-R05 authorized protected static-quality source closure

**FP005-S06-H04-R05_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
R05-OWNER-AUTH-001 applied only the five import/six wrapping repairs; protected
assertions and all 19 FP004 identities unchanged. R05-OWNER-AUTH-002 implements
an exact five-site historical B017 ledger and actual-Owner-Ruff verifier, not
ignore/exclusion. Raw Ruff output is retained; exceptions remain pending actual
evidence, never zero raw violations. R04 semantic repairs preserved.
Full SECURITY→A→C required, no stage reuse/skips. See
`fp-005-s06-h04-r05-static-quality-closure.md`.
Gate A BLOCKED; Production DISABLED; S07/S08/FP006 NOT_STARTED;
Engineering Acceptance NOT_GRANTED. Historical R04 blockage below is superseded
only by these explicit authorizations, not rewritten.

## H04-R04 blocked protected formatting and historical lint decision

**FP005-S06-H04-R04_BLOCKED_OWNER_PROTECTED_SOURCE_AND_LINT_POLICY_DECISION**.
Owner candidate a3ffda97... passed functional tests (SECURITY 20/42/42,
A 225/22/42, C offline 1039 passed/19 skipped/2 warnings and live 42) but
Stage C failed Ruff (29 findings); later gates NOT_EXECUTED.
13 unprotected findings addressed in source, not lint-executed. Protected FP004
file remains byte-identical; its 16 findings (14 inherited, 2 H04 import blocks,
all newly exposed by R03 lint binding) require Owner formatting/lint decisions.
Exact diff and five-site B017 proposal are review-only. Product-source syntax/
compatibility edits remain RED under existing policy: FULL_SECURITY_A_C_REQUIRED;
no partial Stage C reuse authority or policy relaxation is implemented.
See `fp-005-s06-h04-r04-static-quality-closure.md`.
Gate A BLOCKED; Production DISABLED; S07/S08/FP006 NOT_STARTED.

## H04-R03 validation contracts and snapshot reconciliation

**FP005-S06-H04-R03_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Owner candidate `63a273d8...` migrated retained cluster 7720300443366457382 to
fp005_008 successfully; SECURITY 20 and Lab repeats 42/42 passed; Stage A source
210 passed / 3 failed; remaining A and C NOT_EXECUTED.
Fixture aliasing, COUNT/ROW_COUNT false positive and class-split inventory
defects repaired in source only. SECURITY auditAfter was historical prefix,
not full current snapshot; exact 102-event attribution remains unverified.
Independent full/prefix evidence and read-only Owner reconciliation prepared.
SECURITY reuse denied because interpretation/acquisition changed; full SECURITY
→ A → C required. No migration reapplication. Details:
`fp-005-s06-h04-r03-validation-reconciliation.md`.
`FULL_SECURITY_A_C_REQUIRED`; Gate A BLOCKED; Production DISABLED;
S07/S08/FP006 NOT_STARTED; no engineering acceptance.

## H04-R02 bootstrap contract and diagnostic closure

**FP005-S06-H04-R02_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Owner candidate `3772c73b...`: integrity/interpreter PASS; bootstrap TypeError
FAIL exit 1; retained preflight/migration NOT_EXECUTED. Static cause: bootstrap
report dictionary passed as Path to authorized_paths / _validate_root.
Source repair, per-step diagnostics, reporting fallbacks and ordered Owner
preflight script prepared; tests authored, not executed. Failed evidence is
preserved in `docs/fp005-s06-h04-r01-failed-owner-evidence.json`.
Details: `fp-005-s06-h04-r02-bootstrap-closure.md`.
`FULL_SECURITY_A_C_REQUIRED`; Gate A BLOCKED; Production DISABLED;
S07/S08/FP006 NOT_STARTED; no engineering acceptance or fp005_009.

## H04-R01 bootstrap hardening - source complete pending Owner validation

Status: **FP005-S06-H04-R01_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Original Owner attempt on candidate `57c1092a...` remains historical failed
prerequisite evidence: `CandidatePreflight`/candidate integrity PASS;
`RetainedMigrationPreflight` FAILED exit `1` (`ModuleNotFoundError: No module
named 'eaag_domain'` in `fp005_capacity_support.py` via
`fp005_retained_migration.py`); `fp005_008` not reached. Pre-R01 snapshot:
`docs/fp005-s06-h04-r01-starting-candidate.json` (SHA256 `57c1092a...`).
Centralized inert bootstrap `scripts/fp005_bootstrap.py`, hardened PowerShell
orchestrator (explicit `.venv-fp005/Scripts/python.exe`, interpreter/root
checks, env sanitization, native exit preservation, sanitized diagnostics),
non-operational preflight `scripts/fp005_h04_bootstrap_preflight.py`
(candidate-bound evidence; internal resolution failure vs external dependency
classified separately) and tests `tests/fp005/test_fp005_h04_bootstrap.py` are
source-prepared, not executed. `FULL_SECURITY_A_C_REQUIRED` remains mandatory;
no resume skip, no product/migration/privilege/RLS/Audit change, no
`fp005_009`. Gate A BLOCKED, Production DISABLED, S07/S08/FP006 NOT_STARTED.
Details: `fp-005-s06-h04-r01-bootstrap-hardening.md`.

## fp005_008 source prepared - H04 pending Owner validation

S06-AD-058 through S06-AD-065 registered. Option D scalable platform Audit
(`fp005_008_platform_audit_capacity`), bounded history/incremental verification,
authoritative chain state, verified FP005/FP004 target adapters, independent
final FP005/FP004 harnesses, isolated capacity phases and H04 acceptance matrix
are source-prepared, not executed. H04 product/migration delta requires full
`FULL_SECURITY_A_C_REQUIRED`; historical evidence is not relabeled. Retained lab
must not be advanced/reset except explicit Owner token; capacity/exhaustion and
cleanup are separate explicit phases on isolated targets. Organization 1024
backlog semantics: maximum 1024 undelivered accepted, 1025th rejected `53000`
(H03 1023-boundary test expectation corrected). Platform outbox has no new
claim/ack/recovery lifecycle; storage growth/archival deferred S06-AD-063.
Unresolved: all operational validation gates, retained migration evidence,
independent final FP005 clean-install/tests, FP004 19-test preservation,
historical/post capacity and organization validation, and final Owner
acceptance. Gate A BLOCKED, Production DISABLED, S07/S08/FP006 NOT_STARTED.
Docs: `fp-005-s06-aud-cap-matrix.md`, `fp-005-s06-migration-adapter-equivalence.md`,
`fp-005-s06-independent-final-lab-plan.md`, H04 orchestration script
`scripts/fp005_h04_owner_validation.ps1`.

## fp005_007 applied - H03 source prepared pending Owner validation and architecture decision

S06-AD-053 through S06-AD-057 registered. Owner-controlled resume stage,
independent FP005 final-lab profile/harness, CAP-19 isolated test/harness,
FP004 preservation plan, platform capacity architecture report and phased
PowerShell orchestration are source-prepared, not executed. Two explicit Owner
decisions remain: (1) historical FP005 migration wrappers pin retained
endpoint/database/provisioner/marker while unique final target identity and
`fp005_007` hash preservation conflict; additive target-profile migration
adapter or non-unique profile exception must be authorized; (2) protected FP004
tests/wrappers pin historical port/database/marker and require authorization for
a separate target adapter/decision before running all 19 tests. Platform audit
capacity architecture requires approval before any future forward migration.
Historical Owner evidence remains immutable and unexecuted tests are not PASS.
Gate A BLOCKED, Production DISABLED, S07/S08/FP006 NOT_STARTED.

## fp005_007 applied - Foundation harness repair and final lab package pending Owner

Owner-reported candidate `5a10fc9f...`: SECURITY focused 20 PASS, full lab
42/42 PASS; Stage A focused source 137 PASS, PG capability 22 PASS, full lab 42
PASS; Stage C offline 950 PASS / 19 SKIP / 2 warnings, actual PG lab 42 PASS,
Ruff PASS, architecture 132 modules/0 violations, Foundation exit 2 due external
`--output` path; later gates unexecuted. Source now uses unique repository-local
temp Foundation output with boundary checks, evidence copy, cleanup and source
integrity before/after; proposed resume planner/contract and independent
clean-install/CAP-19/FP004-Final plan are prepared but not executed/approved.
Raw Owner evidence:
`docs/fp005-s06-final-validation-owner-evidence.json`; plan:
`docs/13-development/fp-005-s06-independent-final-lab-plan.md`; resume contract:
`docs/13-development/fp-005-s06-evidence-bound-resume-contract.md`. No migration,
privilege, lab reset or acceptance occurred.

## fp005_007 applied - Stage C quality-gate lint repair pending Owner

Owner-reported candidate `cb6423d0...`, cluster `7720300443366457382`, ledger
`fp005_007`: Stage C offline regression `950 passed / 19 skipped / 2 warnings`;
actual PostgreSQL Engineering Lab `42 passed`; canonical Audit/Outbox baselines
preserved exactly (`507/507`); manifest absent before/after; Ruff reported 3
errors and Stage C stopped before subsequent validators. Source repairs:
import-section ordering only in `fp005_management_composition.py` and
`fp005_management_runtime.py` (I001), and exact `InvariantViolation` assertion
with no-operation/no-invalidate/close assertions in
`tests/fp005/test_s06_management_runtime.py` (B017). No runtime, privilege,
migration, RLS/trigger/Audit or skip changes. Raw Owner evidence copy:
`docs/fp005-s06-stage-c-quality-gate-owner-evidence.json`. Use the existing
SECURITY → A → C workflow in the
[management execution handoff](fp-005-s06-management-execution-handoff.md).

## fp005_007 applied - LAB-05 outbox privilege-boundary repair pending Owner

Owner-reported candidate `d7e77e8d...`, cluster `7720300443366457382`, ledger
`fp005_007`: security preflight PASS; focused security `19 passed / 1 failed`
(LAB-05 direct `SELECT audit.outbox` as `eaag_s03_identity` correctly rejected
with SQLSTATE `42501`); LAB-11 and all three R02 branches PASS; manifest absent
before/after; Audit/outbox baseline preserved (303/303); full lab, Stage A and
Stage C not executed. Source moves direct outbox access to explicit
savepoint-scoped negative assertions, preserves Events denial and all positive
Identity definer/field/chain/rollback checks, and maps outbox coverage to the
authorized `audit.fp004_platform_history()` fail-closed outbox-integrity
validation. No privilege/migration change; use the same SECURITY → A → C
workflow in the
[management execution handoff](fp-005-s06-management-execution-handoff.md).
Raw Owner evidence copy:
`docs/fp005-s06-lab05-privilege-boundary-owner-evidence.json`.

## fp005_007 applied - retained-lab security/full-suite compatibility pending Owner

Owner-reported candidate `61f499528f7e0c4a69c3f6d303b8cb67c90240a7afb0f56aa2fe8e5b334db39c`,
cluster `7720300443366457382`, ledger `fp005_007`: catalog and transactional
manifest recovery PASS (32 approvals, 32 intents, 14 organizations, 2
principals; rows absent, manifest removed); CAP repeatability 22/22 PASS with no
teardown errors/manifests; Stage A focused source 137 PASS, focused PostgreSQL
capability 22 PASS; full Engineering Lab 36 PASS / 5 FAIL; Stage C
NOT_EXECUTED. Failures are retained-lab test assumptions only: LAB-05 expected
empty platform Audit history (303 existing records), LAB-11 expected empty
membership tables (28 existing rows), and R02 built genesis-head/fixed-ID events
against existing canonical history (stale head SQLSTATE 40001). Source repairs
make LAB-05/LAB-11/R02 baseline-relative and rollback-only, retain invalid
predicate coverage, add explicit stale/incorrect-head rejection, and add the
SECURITY Owner stage for candidate/lab/catalog verification, focused security,
two independent full-lab runs, manifest absence and Audit/outbox preservation.
No migration change/fp005_008; see the
[management execution handoff](fp-005-s06-management-execution-handoff.md).
Raw Owner evidence copy: `docs/fp005-s06-retained-lab-owner-evidence.json`.

## fp005_007 applied - final fixture cleanup and constraint preflight pending Owner

Owner-reported CAP run 1 at candidate `43550137...`, cluster
`7720300443366457382`, ledger `fp005_007`: 20 passed, 0 test-body failures,
15 teardown errors from unqualified `SET CONSTRAINTS` names; manifest present
after. Source now runs schema-qualified pg_constraint preflight before cleanup,
uses `governance.fp005_approval_intent_fk` / `governance.fp005_intent_approval_fk`,
and recovers/persists exact verified manifests transactionally. No migration
change; use PREFLIGHT then CAP repeatability then Stage A/C from the
[management execution handoff](fp-005-s06-management-execution-handoff.md).

## fp005_007 applied - AD-048 live validation remediation pending Owner

Owner-reported candidate `9af559e4...` at cluster `7720300443366457382`, ledger
`fp005_007`: focused source 116 PASS; PostgreSQL capability 18 PASS / 2 FAIL /
14 teardown errors; Stage A failed; Stage C skipped. Source-only remediation:
manifest-backed exact fixture cleanup (no prefix ownership deletion),
catalog-OID privilege probes with operator denied SQLSTATE assertion, and
CAP-11b independent-workspace-authority fixture correction. No forward migration
is required; applied `fp005_007` SQL/wrapper unchanged. Use the two-step CAP
repeatability then Stage A/C workflow in the
[management execution handoff](fp-005-s06-management-execution-handoff.md).

## fp005_007 applied - AD-048 source test repair pending Owner

Owner-reported fp005_007 migration PASS (ledger fp005_007, focused source
89 PASS / 1 FAIL, CAP and Stage C NOT_RUN). Source-only AD-048 grant validator
repair and negative controls are prepared; SQL/wrapper unchanged; resume Owner
workflow from ledger fp005_007 without reapplying migration. See
[management execution handoff](fp-005-s06-management-execution-handoff.md).

## fp005_007 Capability Integration Repair - source ready

Owner-reported fp005_006 migration PASS (ledger fp005_006, 22 live PASS / 7 FAIL,
Stage A failed, Stage C not executed). Forward `fp005_007_management_execution`
source and CAP-01..20 tests are prepared; Owner Stage A/C execution pending.
See [management execution handoff](fp-005-s06-management-execution-handoff.md).
No live execution by agent; Gate A BLOCKED, Production DISABLED, S07/S08/FP006 NOT_STARTED.

## fp005_004 / fp005_005 unpublished candidate repairs - Owner execution pending

The Owner authorized candidate-only creation-time syntax repairs. Two are now
prepared with preserved original bytes/hashes and exact diffs:

- `docs/migration-repairs/fp005_004/`: workspace_id alias (42703).
- `docs/migration-repairs/fp005_005/`: CASE parenthesization (42601, H02-R02).

SQL bodies and wrapper hash guards are updated; migration graph unchanged.
[Current Owner Stage A/C handoff](fp-005-candidate-migration-repair-handoff.md).
The agent did not execute Docker/SQL/migrations/tests/validators under the new
responsibility boundary. Prior 42703/42601 reports remain immutable history.
Sanitized migration diagnostics (`scripts/fp005_migration_diagnostics.py`) and
explicit Stage C prerequisite handling were added; they are source-only.

## ENG-GOV-001 / ENG-LAB-001 actual integration checkpoint

The Owner resolved H02 profile/approval authority and delegated bounded internal
implementation evolution; [governance policy](engineering-governance-evolution.md).
A new owned PostgreSQL17.7 lab now executes real migrations/security tests.
Actual fp005_004 creation fails SQLSTATE42703 in context_candidates ORDER BY;
fp005_003 remains committed after rollback. [Exact evidence/repair boundary](postgresql-development-integration-lab.md).
This is an immutable historical-migration repair decision, not a repeat request
for profile/approval or fp005_006 authorization. No production/formal phase acceptance.

## FP005 S06-H02 Option D feasibility

S06-AD-026–038 now approves dedicated coordinated management SERIALIZABLE execution
while ordinary Identity remains unchanged. The old isolation direction is not
re-requested. [H02 contract](fp-005-s06-h02-coordinated-management-execution.md)
records a remaining dedicated login/profile authority and independently verifiable
approval-binding prerequisite: existing FP005 coordination is NOLOGIN and the
operator port is process-local bool-only. No role, credential issuer, approval
ledger or permissive capability proof is invented. Feasibility is blocked pending
the narrowly specified additional decisions; source/static is not SQL execution.

## FP005 S06 capability envelope — coordinated-writer contract conflict

The Owner accepted interoperability and authorized fp005_006, verifier and exact
graph updates; those permissions are not being re-requested. Before SQL,
[capability contract preflight](fp-005-s06-capability-preflight.md) identified
the retained coordinated-writer guard rejecting the fixed Identity login for
real subjects, while its coordination path requires SERIALIZABLE rather than
the accepted READ COMMITTED profile. A bounded security-contract resolution is
required; no guard bypass, new migration, privilege or activation was implemented.

## FP005 S06 interoperability correction / capability migration authorization

S06-AD-001–010 authorizes the bounded Identity reader correction. A shared
canonical reader and actual-writer offline regressions now address the original
interoperability defect. [Resumption review](fp-005-s06-resumption-review.md)
records the new source-discovered capability migration authorization boundary:
no definition for the required management capability, private INVOKER primitives,
and explicit preservation of current migration heads under Owner §15.
No new migration candidate, graph change or operational activation occurred.
Historical discovery below remains evidence of the original failure.

## FP005 S06 protected Identity/Audit integration stop

S05/H01 now have explicit bounded Owner engineering acceptance. S06 discovery
reproduced a source interoperability defect: the protected Identity platform
history reader rejects valid accepted management events with resource references.
[Exact source references, reproduction and bounded authorization required](fp-005-s06-discovery.md).
The protected source is unchanged; no operational activation or global VAL closure.

## FP005 S05 offline validation remains incomplete

H01 follow-up: Owner authorized exact protected-test reconciliation and final
source review, recorded in [H01 review](fp-005-s05-h01-review.md).
The following six-failure checkpoint is historical; H01 execution evidence is
separate and does not erase it. No global VAL closure is authorized.

Both architectural blockers are Owner-resolved in the
[S05 decision register](fp-005-s05-audit-decisions.md). The expanded offline
run has six unresolved failures: historical fixed migration-head assertion
and five `-I` subprocess import-environment failures. Protected tests are not
modified or skipped. [Exact evidence, minimum resolution and S08 gaps](fp-005-s05-canonical-audit.md).
No global VAL closure, S05 acceptance or runtime activation is claimed.

## FP005 resumed implementation — unresolved, no global VAL closure

- SQL capability/migration/target-verifier/composition source is incomplete,
  separately from the missing new-target protected execution authority.
  Do not classify this as implemented-pending-protected-validation.
- Complete authoritative A01–A55 wording is registered in
  `fp-005-acceptance-criteria.md` and verified by
  `tests/fp005/test_acceptance_register.py`. Requirements remain separate from
  execution evidence; PostgreSQL/capability/runtime and protected validation
  still block acceptance.
- Name and typed organization/workspace settings editing exists in Memory/HTTP/
  frontend with revision and Policy compatibility checks; SQL persistence and
  the remaining SQL capability/runtime work below remain incomplete.
- Memory canonical 4096 capacity boundary is tested, but SQL platform consumption,
  validation budget, actual restarts and durability remain unexecuted.
- See [resumed evidence and limitations](fp-005-resumed-engineering.md).

## FP004 accepted controlled limitations

Formal [Owner acceptance](fp-004-owner-engineering-acceptance.md) retains the
following limitations; this consolidates earlier FP004 notes, not duplicate global
issue creation. Existing VAL013/VAL017 and security gates remain open.

| Retained limitation | Remediation owner / required boundary |
|---|---|
| Local HTTP non-Secure cookie exception | Runtime/security owner: reviewed TLS deployment before non-loopback use |
| 4096-event platform Audit capacity | Audit owner + each persistent platform package: inspect consumption, projected events and remaining capacity; remediate before exhaustion even before FP048; mandatory Audit never disabled/discarded |
| No external Audit delivery | Audit/delivery package owner: separately approved sink/retention/backpressure validation |
| No production secrets backend | Secret Management owner / VAL013: protected lifecycle/backend validation before production |
| Plain SHA256 cannot resist malicious privileged DBA | Audit/security owner / VAL017: production integrity trust decision and validation |
| Psycopg binary libpq 16.4, CVE-2025-1094 caveat | Dependency/security owner: reviewed binary refresh/advisory assessment before broader deployment; current UTF8/bound-query path does not quote into psql |
| Principal-self authorization only | Policy + future context owners: reviewed action/capability extensions, no implied tenant/platform administration |
| No operational SLO/capacity/recovery validation | Runtime/operations owner: bounded operational validation before release readiness |
| ORACLE NEXUS trademark clearance unverified | Product/legal owner: external clearance before commercial claims |
| Synthetic blocklist/controlled bootstrap | Identity/security owner: production corpus/operator/recovery review; no default credential or bootstrap replay |

Future persistent features must share application contracts/approved ports,
retain explicit Memory/SQL composition and applicable parity checks, and never
depend on ControlledStore internals or silently fall back. Stateless features
need no unnecessary persistence. Platform actions require reviewed capabilities.

## FP004-D01 implementation blockers (not global VAL closure)

Final disposition: B01–B05 resolved within the executed controlled profile;
[evidence and remaining controlled limitations](fp-004-engineering-closure.md).
The following blocker paragraphs are historical discovery checkpoints.
No global VAL issue, Gate A or Production status changes.

Integrated completion update: B04 is implemented via a shared Identity transaction
and Policy port; B05 Memory fixed-window/initial-subject protection is corrected.
B03 has dedicated base-verifier source/probe tests, not actual target proof.
B01/B02 and persistent composition remain open. Docker metadata preflight failed
because the Linux Engine pipe is unavailable; no protected operation followed.
[Actual execution](fp-004-integrated-engineering-progress.md).

Dual-profile direction is OWNER_APPROVED. PostgreSQL composition remains blocked:
canonical Audit accepts organization scope only but bootstrap/Identity emit platform
events; dedicated target conflicts with historical fixed verifier; cross-process
authoritative current-read transaction is missing; Memory/SQL throttle windows and
initial-platform-subject disablement differ. These require reviewed additive
security mechanics, not DB execution alone.
[Exact sources, reuse and remediation](fp-004-dual-profile-assessment.md).
No historical target access or migration/grant/RLS change was performed.

## FP-004 controlled integration disposition

Owner explicitly approved the bounded dependency and security composition decisions
FP004-DEP-01 and FP004-SEC-01 during this package. The process-local identity/session/
Governance/Audit profile has no restart durability or PostgreSQL claim. Principal-self
Policy does not authorize tenant or platform-management actions. Numeric-loopback
HTTP uses an explicit controlled-only non-Secure cookie exception with HttpOnly,
SameSite Strict, exact Origin/custom-header CSRF and Host enforcement. The existing
Argon2 graph is hash-pinned; direct OSV query was unavailable (HTTP 403), while
versioned PyPI vulnerability metadata had no entries. These are scoped facts and
limitations, not global VAL-001/002/006/013/016/017 closure. Gate A BLOCKED;
Production DISABLED. [Package specification](fp-004-identity-session.md).

Slice07.2 [report](phase-01-slice-07-2-report.md): versioned v1alpha2 dual-actor Audit, authoritative
Workspace scope, integrity-aware protected admission and fail-safe emergency revocation are
implemented offline. The candidate `s072_001` migration is authored, not executed; six new owner-only
PostgreSQL tests are authored, not run. VAL-013/017 and all other open issues remain Open;
INT-R03 unresolved for production; Gate A Blocked; production Disabled.

**Current Slice 07 status:** VAL-013 remains Open. The isolated candidate exposes policy vocabulary,
workload authentication and durable Audit gaps. See the [decision register](slice-07-secret-decisions.md).
VAL-017 and INT-R03 keep their existing dispositions.

**Slice 06.4 closeout — AUD-ACCEPT-01 (2026-12-10):** Isolated Audit Foundation
accepted for Slice 06 through 06.4 only. User-operated `s064_001` migration is committed;
604/604 offline, 199/199 PostgreSQL and 803/803 combined tests passed, with all 803 exact
identifiers retained. Final Capture/Repeat/Verify and 30/30 historical subset comparisons
passed; 45 integrity blocks are attributable to fresh synthetic fixture scopes.
AUD-INTEGRITY-002 is closed only in the tested isolated scope. INT-R03 remains an unresolved
production trust-boundary requirement despite limited isolated acceptance. P1-011 and P1-010
remain Partial; VAL-017 and other validation issues remain Open; Gate A Blocked; Production
Runtime Disabled. P1-012 is Not started; isolated synthetic development may begin after
controlled publication. No production authorization or publication authorization follows from
this acceptance. See the [accepted closeout](phase-01-slice-06-4-closeout-report.md) and
[evidence inventory](../slice-06-4-closeout-evidence.json).

**Earlier stage snapshots (historical, superseded for current status by AUD-ACCEPT-01):**

**Earlier Slice 06.4 Patch 3 status:** INT-D01–INT-D16 approved. Patch 2 user validation
passed 580 offline tests, 776-ID discovery and Foundation. Patch 3 hardens the unapplied
`s064_001` candidate: rejected quarantine has no latch side effect, and catalog inspection
checks complete RLS predicates. The [hardening report](phase-01-slice-06-4-hardening-report.md)
and [offline/read-only handoff](slice-06-4-hardening-handoff-v3.md) govern the next review.
Fresh Windows validation and read-only preflight remain required; migration execution and
live regression orchestration are not authorized. AUD-INTEGRITY-002 and VAL-017 remain Open;
P1-011 Partial; Gate A Blocked; production disabled.

Slice 06.3 is **accepted in isolated validation scope** by the architecture owner (D01).
AUD-LEASE-001 and AUD-VALIDATION-003 are remediated within that scope; `all01` remains failed
and `rec01` remains the accepted historical recovery. [Closeout](phase-01-slice-06-3-closeout-report.md)

**AUD-INTEGRITY-002 remains Open.** Slice 06.4 has begun with the approved INT-D01–INT-D10
principles (D02). The bounded, record-local reconstruction and quarantine-only candidate
is implemented in source; chain-dependent delivery eligibility remains an explicit decision
blocker and live PostgreSQL evidence is pending. VAL-017 remains Open, P1-011 Partial,
Gate A Blocked and Production Runtime Disabled. P1-012 has not started.
[Partial remediation and decision gate](phase-01-slice-06-4-report.md)

Slice06 final closeout: [evidence/security review](phase-01-slice-06-final-validation-report.md)
confirms actual user28/28 focused,161/161 PostgreSQL and624/624 combined passes plus26-table
non-empty preservation, but finds **AUD-LEASE-001: SOURCE-CONFIRMED DEFECT**. Applied
`audit.transition` uses pre-row-lock time for lease validation/creation. **REMEDIATION REQUIRED —
SLICE 06.3**, via a new incremental migration; never rewrite applied s06_001. See
[lease review](../slice-06-closeout-lease-fencing-review.json). VAL-017/all other open issues
remain Open; production audit/authorization/protected runtime stay disabled.

Slice06.2: [source-level completion report](phase-01-slice-06-2-report.md) supplies restricted
audit capabilities, SQL payload validation, retained unique fixtures, real mutation/event/outbox
acceptance tests and executable reviewed stages. Candidate eligibility is for user-operated
validation only; no PostgreSQL evidence was executed by the agent. VAL-017 and all other open
issues remain Open; production audit/authorization/protected runtime stay disabled.

Slice06.1 correction: [partial remediation](phase-01-slice-06-1-report.md) supersedes the earlier
Slice06 READY recommendation. Runtime audit capabilities, database payload validation, safe
fixtures, mutation atomicity evidence and executable staged provisioning remain blockers.
The unapplied audit migration is explicitly guarded against execution. VAL-017 remains Open;
443 offline passes are not database/security acceptance. Do not provision/migrate yet.

Slice06: [report](phase-01-slice-06-report.md), [VAL-017 matrix](../slice-06-val017-matrix.json)
and [audit guarantee matrix](../slice-06-audit-guarantee-matrix.json) add isolated storage/transport/
saturation/duplicate/tamper evidence to VAL-017, not closure. P1-011 Partial. Production event
ordering, cryptographic trust anchors, retention administration, platform-scope audit and durable
delivery remain open; VAL-001/002/006/013/016/017 and all other issues stay Open.

Slice05.2/05.2.1 final closeout: [final validation report](phase-01-slice-05-2-final-validation-report.md)
and [closeout evidence](../slice-05-2-closeout-evidence-review.json) record successful actual user
validation (2/2 focused,133/133 PostgreSQL,509/509 combined) and preserved historical parity.
Recommended architecture-owner isolated acceptance with two documented non-blocking limitations
(diagnostic marker instrumentation and inferred persisted-membership state). P1-010 remains
Partial; VAL-001/002/006/013/016/017 and every other register item stay Open; production
selection/epoch/runtime/audit and external-engine conformance remain deferred.

Current Slice05.2 contributes [offline reference-policy evidence](phase-01-slice-05-2-report.md)
to VAL-006, not closure. P1-010 Partial. The [Proposed decision brief](slice-05-2-policy-decisions.md)
records unresolved mandatory selection/combining, obligation composition, analytics grant/action
mapping and production fact/epoch/enforcement semantics. Unsupported paths deny. No migration,
privilege expansion, production authorization or durable audit is enabled. VAL-001/002/006/013/
016/017 and every other register item remain Open; historical assessments below retain their
original scope and execution state, superseded only for current P1-010 progress.

Current Slice05.1 closeout: [final user evidence](phase-01-slice-05-1-final-validation-report.md)
confirms378/378 tests,131 PostgreSQL, exact workspace revocation/revalidation, retained privilege
controls and Foundation passed. The two original defects are remediated within the tested
isolated scope; historical failures below and their reports remain preserved. Recommend
architecture-owner isolated acceptance/pre-commit review only. P1-009/prerequisites Partial;
P1-010 Not started. VAL-001/002/006/013/016/017 and every other register item remain Open;
protected runtime is disabled. General workspace coverage, production authority, recovery,
audit durability, licensing and exhaustive revocation/concurrency guarantees remain unapproved.

## Historical Slice05.1 implementation/remediation assessments (superseded by closeout)

Latest Slice05.1 evidence confirms application continuity scope mismatch, not a demonstrated
grant failure. The [narrow correction](phase-01-slice-05-1-continuity-remediation-report.md)
retains organization-only enrollment and explicit mutation authority; independent workspace
coverage and general product administration authority remain unsupported/unapproved. No
migration is needed. PostgreSQL correction/race validation is pending the
[versioned handoff](slice-05-1-continuity-remediation-handoff-v1.md). All VAL issues stay Open.

Current Slice05.1 remediation: user applied/repeated s051_001, passed3 targeted tests,
then recorded3/19 and4/342 execution errors. A global workspace fixture-ID collision is
source-confirmed and narrowly corrected; workspace revocation coverage preconditions remain
under investigation without bypassing continuity. See the
[remediation report](phase-01-slice-05-1-remediation-report.md) and
[safe diagnostic handoff](slice-05-1-remediation-handoff.md). No SQL/privilege change is
justified by current evidence. P1-009 Partial; P1-010 Not started; all VAL gates remain Open.

Slice05.1 unresolved validation: [context design](slice-05-1-context-resolution.md) and
[report](phase-01-slice-05-1-report.md) contribute isolated offline evidence only. New read
capabilities and named concurrency schedules remain pending real PostgreSQL execution.
Platform/non-human/OIDC/delegation/resource paths deny. No production TTL, global revocation,
grants, operator/recovery or audit approval is claimed. VAL-001/002/006/013/016/017 stay Open.

Status: draft engineering specification; no production implementation exists.

## Central technical validation register

All items remain **Open** against their full resolution criteria; isolated technical evidence below is not issue closure. Owners are accountable roles, not invented assigned people. Evidence and resolution must be recorded before the corresponding gate; no dates/estimates/results are fabricated.

| ID | Question | Owner role | Required evidence/decision | Gate |
|---|---|---|---|---|
| VAL-001 | Technology licensing review | Authorized legal/engineering reviewer | Exact artifacts, upstream license texts, transitive notices and commercial redistribution assessment | Before adding/releasing dependencies |
| VAL-002 | Dependency version compatibility | Build/architecture owner | Pinned Python/Node/driver/UI/analytics matrix and clean reproducible build | Before production dependency selection |
| VAL-003 | MCP protocol compatibility | Integration owner | Selected spec/official SDK versions, auth/session/negotiation/tool-result tests | Before MCP implementation claims |
| VAL-004 | SQL dialect support | Query/connector owner | Per-dialect AST, rewrite, safe-function, read-only and cancellation tests | Before enabling each SQL adapter |
| VAL-005 | Cross-source query limitations | Query/semantic owner | Supported operator/type/join matrix, transfer permission/locality and deny behavior | Before federation capability enabled |
| VAL-006 | Policy enforcement design | Security/Governance owner | Combining/obligation contract, revocation races, row/column enforcement and candidate evaluator review | Before protected execution |
| VAL-007 | Plugin sandbox implementation | Runtime/security owner | Threat-driven process/container/WASM evaluation with breakout/resource tests | Before executable untrusted extensions |
| VAL-008 | BI protocol compatibility | BI owner | Named consumer/version/mode/protocol test including identity and downstream caching | Before P1 BI support claims |
| VAL-009 | Data plane communication security | Security/deployment owner | Workload identity, mTLS/capability replay/audience, expiry and locality design tests | Before control/data-plane dispatch |
| VAL-010 | Performance and capacity targets | Runtime/operator owner | Representative workload, reference hardware and measured admission/latency/resource behavior | Before sizing guidance/release |
| VAL-011 | Production SLOs | Product/operator owner | Approved availability/latency/durability targets, error budgets and alert ownership | Before production release |
| VAL-012 | Air-gapped dependency distribution | Build/deployment owner | Signed offline artifact bundle, notices, installation/upgrade with blocked egress | Before claiming air-gap readiness |
| VAL-013 | Secret storage implementation | Security/operator owner | Selected backend, bootstrap/rotation/revocation/recovery and brokered capability PoCs | Before real credentials |
| VAL-014 | Backup and recovery objectives | Database/operator owner | Approved RPO/RTO, key/material recovery and isolated restore rehearsal | Before production release |
| VAL-015 | Resource publication/revision/package refinements | Domain architecture owner | Review ADR-036/037/038/041/045, snapshot triggers and import transaction compensation | Before persistence mechanics |
| VAL-016 | Local identity and administrator bootstrap | Identity/security owner | Session/password/token design, recovery, rate/replay protection and offline login tests | Before platform foundation enabled |
| VAL-017 | Audit outage and retention | Security/operator owner | Mandatory audit-intent behavior, bounded spool decision, integrity/retention/access tests | Before protected effects |
| VAL-018 | Commercial licensing domain | Product/legal owner | Decide whether entitlement checks exist and preserve offline independence | Before any enforcement added |
| VAL-019 | Resource kinds without detailed schemas | Owning context authors | Dataset/BIPublication/Monitor/Dashboard kind schemas and valid/invalid fixtures | Before kind-specific import/API enabled |

## Scope conflicts resolved by this foundation

P0 schema/revision foundation does not pull P1 configuration import/export into P0. P0 charts do not imply P1 dashboard building. P0 isolated execution does not imply a P1 runnable scheduler or P2 distributed planes. P0 security denies BI/export where adapters are absent; positive adapter/extraction tests remain P1. Mandatory uniform lifecycle/human approval are rejected. No pre-existing architecture conflict was found during inspection.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 individual reconciliation

The original nineteen rows above are preserved verbatim as the baseline owner/evidence/gate commitments. Their current detailed dispositions, severity, phase, related ADRs/specifications, evidence gaps, resolution criteria and actions are in the [complete coverage report](technical-validation-coverage.md) and [machine-readable coverage](validation-coverage.json). These are a detailed view of this register, not a competing issue numbering system. No original issue was removed, merged, renumbered or resolved by this phase.

Critical VAL-006/013/016/017 remain blockers at policy effects, real credentials, authentication/bootstrap and required audit effects respectively. Pure domain/fake-port work can be reviewed independently. VAL-019 now has boundary schemas and shape tests, but kind-specific semantics/runtime enablement remain pending. VAL-015 recognizes Accepted ADR-036 separation while preserving proposed lifecycle/publication/revision/package mechanics and P1 import/export.

Issue closure requires actual original evidence and explicit approval. Valid statuses are Open, Design specified, Contract validated, Technical validation pending, Implementation pending, Runtime validation pending and Resolved. A contract test pass can describe a contract's structural state, never close a runtime security issue.
# Slice 01 supplemental evidence

Slice 04.1 final user evidence confirms the CHECK-helper EXECUTE defect (42501) and
successful narrow s041_003 correction/repeat provisioning. All5 targeted,20 coordination
PostgreSQL and283 combined tests pass with zero failures/errors/skips; Foundation is clean.
Original13/17 and270/274 failed executions and pre-correction diagnostics remain unchanged.
See [final review](phase-01-slice-04-1-final-validation-report.md). The isolated coordination
scope is validated; VAL-001/002/006/013/016/017 remain Open against their original gates,
ADR-060 remains Proposed, and production remains disabled. Lifecycle/retention, group/
general platform/resource administration, real operator/OIDC/recovery, durable audit and
production delegation/dependency approval remain outstanding.

Historical Slice 04.1 implementation-stage assessment (superseded by final evidence above):
proposed local transaction participants and authoritative projection adapters:
[report](phase-01-slice-04-1-report.md), [ADR-060](../adr/ADR-060-local-security-transaction-participants.md).
New database grants/migrations/SSI concurrency are **unverified pending user execution**.
Managed organization suspension/reactivation remains blocked pending coverage-retention rules.
VAL-006/016/017 remain Open; VAL-001/002/013 production gates are unchanged.

Slice 04 evidence: [report](phase-01-slice-04-report.md) and
[VAL matrices](../slice-04-validation-matrix.json). VAL-006/016 remain Open: RBAC is a
candidate input only; cross-context Identity disable/organization lifecycle and actual
bootstrap RoleAssignment atomic coordination are unavailable. Production use of separate
Slice03 fixture tools with managed administrators is prohibited pending coordination.
Candidate grant IDs/action mappings and administrative coverage mechanics are Proposed,
not approved customer policy. VAL-001/002/013/017 gates remain unchanged.

Slice 03 supplements, never closes, VAL-001/002/006/013/016/017. See the
[report](phase-01-slice-03-report.md), [VAL-016 evidence matrix](../slice-03-val016-matrix.json)
and [proposed candidate mechanics](slice-03-security-mechanics.md). New hashing dependency
metadata/hashes and actual isolated tests do not imply licensing/security approval. Local
password verifiers are not general Secret Management; synthetic audit/grant records are
not production audit or entitlements. Real administrator recovery/operator verification,
OIDC interoperability, key custody/rotation and full denied-event audit handling remain open.
Slice 03 narrowly applies the absolute-ending identifier correction to Principal.principalId
and AuthenticationContext.sessionId; existing valid identifier space is preserved.

Slice 02 update: [report](phase-01-slice-02-report.md) adds hash-verified candidate
dependency/clean Windows install evidence (VAL-001/002), RLS/role/pooling definitions
and opt-in PostgreSQL tests (VAL-006, not executed). No issue is Resolved. VAL-013/016/017
remain unchanged blockers. VAL-015 publication/revision/package mechanics are not
implemented; aggregate edit versions and stored policy reference strings do not approve them.
The terminal-newline discrepancy is confirmed and narrowly corrected for Slice 01
Organization/Workspace/principal/resource/settings fields and inline Phase 1 OpenAPI IDs.
Other pre-existing schema identifier patterns remain a separately reviewed follow-up;
no wholesale schema rewrite was performed.

See [Slice 01 report](phase-01-slice-01-report.md) for development dependency provenance,
isolated domain/fake-port tests and partial requirement traceability. VAL-001/002/006/013/016/017
remain open with their original required evidence and approvals unchanged.
Contract review follow-up: canonical identifier regex uses `$`, which may accept a final
newline in JSON Schema validation; domain uses strict full-string matching and rejects it.
Schemas were not changed. Decide whether to tighten the canonical grammar in a separately
reviewed contract change. No new architecture decision or approval is inferred.

# ACC-01-ORG validation register entries (source authoring only)

## Pencil page presentation adoption — Owner validation pending

The Owner requested Organizations & Workspaces implementation against the shared
`oracle-nexus-admin.pen` design. Directory, overview, workspace master/detail,
creation/confirmation presentation and keyboard behavior reuse existing controls,
tokens and APIs. Cross-tenant/denied preview and read-only selection
tests are authored, not executed. No backend, migration, dependency or ORG-AD
decision changed. Source/Console and full theme/RTL/responsive/accessibility
visual acceptance remain open. Unsupported reference proposals are documented
without simulation in the [Pencil UI handoff](acc01-org-pencil-ui-handoff.md).
Historical R09 Upgrade evidence and R10 source/tooling records stay preserved.

## R10 confirmed orchestration correction — pending Owner Runtime validation

**ACC-01-ORG-H01-R10_SOURCE_COMPLETE_PENDING_OWNER_RUNTIME_VALIDATION**.
Owner R09 Upgrade passed on the unchanged task target through `acc01_004`,
including live PostgreSQL typing and before/after preservation checks. Do not
reopen/replay its migrations. Successful evidence
`acc01-org-validation-29fece3545b647499512c1738969efff` remains preserved.
The subsequent Runtime report records successful fingerprint generation but
lost the pre-native exception. Owner's isolated reproduction confirms cold-path
success-stream contamination (`PropertyNotFoundStrict` before compose writer);
the cached path returns five arguments successfully.

R10 changes only validator tooling, executable isolated PowerShell regression,
candidate integrity inventory and documentation. Recorded progress now uses the
Information stream, cold/cached return shapes fail closed, and structured
allowlisted operation/category/error/action/native-exit/evidence context survives
the outer catch. Runtime checks the existing upgraded ledger before deployment.
No security/architecture decision or frozen migration identity changed.
SourceContracts includes executable cold/cached, stream, shape, malformed,
pre-native and native-exit regressions; they have not been executed by the agent.
ORG-VAL-001 migration upgrade/typing/preservation is supported by Owner R09
evidence; remaining hierarchy/provisioning/runtime aspects of ORG-VAL-001/002/009
still require Runtime → DurableHTTP → Restart. No broader security/concurrency,
engineering acceptance or production claim is made. See the current
[handoff](acc01-org-handoff.md); prior R09 pending/Upgrade commands below are
historical, not the next execution sequence.

## R09 authorized migration correction — pending Owner validation

**ACC-01-ORG-H01-R09_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION** under
`ORG-R09-OWNER-AUTH-001`. Owner confirms both candidate migrations unpublished
and unapplied elsewhere, and independently verified rollback to `acc01_002`
on the original task/cluster with no additive objects and counts `2/2/2/2/4/4`.
Exactly eight transient recursive array anchors were normalized to `varchar[]`;
no stored type, guard, signature, ACL, policy or approved ORG-AD decision changed.
Original/corrected identities and exact SQL diff are recorded in
[R09 authorization](../migration-repairs/acc01-org-r09/authorization.json) and
[handoff](acc01-org-handoff.md).

ORG-VAL-001/002/009 remain open pending actual Owner PostgreSQL upgrade,
preservation, hierarchy/initial-administration and restart evidence. Upgrade now
requires live original-42804/corrected-multistep checks, read-only before/after
row/security digests and both normal guarded additive migrations; DurableHTTP
adds multilevel/ancestor/denied/tenant checks and read-only provisioning/Audit
verification. Static/fake tests are not SQL compatibility evidence. No live
Audit-failure injection, concurrency proof or acceptance is claimed. Historical
R08 candidate/failure evidence and accepted ACC-01 artifacts remain preserved.
The entries below describe prior source-authoring checkpoints; R09 supersedes
their statements that candidate `acc01_003` must remain byte-identical.

These entries record unresolved validation and product-boundary questions for the
ACC-01-ORG source package. They do not close any historical VAL item or grant Owner
acceptance. See the [ACC-01-ORG handoff](acc01-org-handoff.md) and
[architecture decisions](../03-architecture/acc01-org-decisions.md).

- **ORG-VAL-001 — Owner PostgreSQL migration execution**: `acc01_003` and the
  additive H01 successor `acc01_004` DDL/functions, triggers, projections,
  approval-bound workspace creation (including fixed initial Workspace
  administrator provisioning) and effective lifecycle execution require actual
  Owner execution on a newly attested task target. Source static checks are not
  SQL validation; `acc01_003` bytes are preserved unchanged.
- **ORG-VAL-002 — Owner upgrade and restart evidence**: the guarded additive
  upgrade from `acc01_002` or `acc01_003` to `acc01_004`, existing data
  preservation (including persisted initial-admin membership/fixed self role),
  durable hierarchical journey and restart/outage recovery require fresh Owner
  evidence. No test/build/runtime operation was executed by the agent.
- **ORG-VAL-003 — Browser acceptance**: visual/UX acceptance for the redesigned
  Organizations & Workspaces, dialogs, explorer, switcher, RTL/LTR, light/dark,
  hard reload and accessibility remains Owner browser work.
- **ORG-VAL-004 — Membership provisioning gap**: H01 addresses the bounded
  journey failure in source by allowing an explicitly authorized Workspace
  creation request to name an initial Workspace administrator (`administratorId`)
  and atomically provision only that Workspace membership plus a fixed
  self-scoped Workspace administrator role/assignment. Legacy creation without
  an initial administrator remains unprovisioned, the creator is not granted
  access unconditionally, and this is not a general membership/role
  administration subsystem. Owner validation of the H01 path (see ORG-VAL-009)
  is still required; broader membership-management UI/API product priority
  remains deferred.
- **ORG-VAL-005 — Velora dependency approval**: suitable installed Velora
  Dialog/Sheet/AlertDialog, Tree View, searchable Combobox/Popover, Tabs,
  Breadcrumb, Toast and Empty State components are not present in the reviewed
  shared-ui catalogue. The refreshed
  [ACC-01-ORG Velora adoption](acc01-org-velora-adoption.md) records verified
  Velora and official shadcn registry availability, dependencies/licensing and
  exact Owner-only commands where applicable. No dependency was installed and no
  package-manager/registry command was executed; source-owned accessible shells
  remain in use pending approval.
- **ORG-VAL-006 — Operational context activation**: the approved context model is
  authoritative per-request selection; no server-global mutable selected-context
  endpoint exists in the ACC-01 runtime. The header switcher is management
  inspection navigation only. Decide in ACC-02+ how operational context selection
  is surfaced without weakening per-request authority.
- **ORG-VAL-007 — Deferred Policy/resource inheritance engines**: ORG-AD-004 and
  ORG-AD-006 are documented future enforcement/integration contracts only. The full
  hierarchical Policy Resolution Engine and automatic resource-inheritance engine
  are deferred until their owning feature packages and actual resources exist.
- **ORG-VAL-008 — Per-resource inheritance opt-out**: documented open product
  decision; not implemented or exposed in ACC-01-ORG.
- **ORG-VAL-009 — H01 Workspace initial-administration validation**: authorized
  root/child creation and immediate discovery/management, fixed self-only
  Workspace role, unauthorized assignment and escalation rejection, cross-Org
  rejection, atomic rollback on provisioning/Audit failure, preservation of
  direct/inherited semantics, Memory/SQL parity, `acc01_004` fresh/upgrade and
  durable probe/restart evidence, and explicit-initial-administrator browser
  navigation/acceptance are authored in source but not executed by the agent.
  Owner execution of `scripts/acc01-org-owner-validation.ps1` against a newly
  created, positively verified task-owned target remains required.
- **ORG-VAL-010 — H01-R01 source remediation revalidation**: Owner SourceContracts
  execution reported 11 failures (41 total, 30 passed) with shared Memory
  membership-key inconsistency, plus three fixture/assertion corrections. R01
  canonically stores/looks up Memory memberships by `principal_id: str`,
  corrects the affected fixtures without weakening authorization assertions,
  improves validator diagnostics/JUnit evidence and refreshes the source
  manifest. Owner SourceContracts, MemoryHTTP, Console, upgrade/fresh/runtime,
  durable probe, restart and browser stages are all still pending re-execution;
  no runtime resolution is claimed.
- **ORG-VAL-011 — H01-R02 parent discovery concealment reconciliation**: R01
  SourceContracts passed 40/41 tests; the remaining failure was a test requiring
  only `AuthorizationDenied` where discovery's missing-parent path raises the
  designated concealment exception `MissingReference`. R02 corrects that narrow
  test expectation, adds public HTTP regression coverage for authorized,
  unauthorized, missing, cross-Organization and structurally invalid parent
  filters, and preserves the established indistinguishable 404 concealment
  contract. Owner re-execution of all validation stages remains pending.
- **ORG-VAL-012 — H01-R03 Console asset MIME reconciliation**: R02
  SourceContracts passed 426 combined tests with only the ProductConsole asset
  content-type assertion failing (`text/javascript` vs intentional
  `text/javascript; charset=utf-8`). R03 corrects the test to validate exact
  media types and narrow permitted parameters, preserves font/asset/security/
  fallback checks, and leaves production MIME mappings unchanged. Owner
  re-execution of SourceContracts, MemoryHTTP, Console and remaining stages
  remains pending.
- **ORG-VAL-013 — H01-R04 Frontend state/type remediation**: R03 SourceContracts,
  domain/backend, regression, foundation and MemoryHTTP stages passed 487
  combined Python tests; Console typecheck failed on an unreachable DataGrid
  loading comparison in the ready branch and an incomplete Workspace Explorer
  expired-error union. R04 removes the unreachable prop while preserving
  explicit initial loading, mirrors the authoritative `ResourcePhase`/session
  restore contract for expired errors, adds focused frontend regressions and
  refreshes the manifest. Owner Console typecheck/tests/build and subsequent
  validation stages remain pending.
- **ORG-VAL-014 — H01-R05 Frontend functional remediation and Console diagnostics**:
  R04 TypeScript typecheck passed; Vitest failed 5 of 187 test cases in 3 of 21
  files. R05 corrects the ambiguous context-switcher query, protects management
  test interaction behind the authoritative `ProtectedRoute` session boundary,
  updates outdated review-step and i18n-direction assertions without weakening
  authorization/server-search coverage, and adds dependency-free Vitest JSON
  reporting/ANSI-safe failure diagnostics to the Owner workflow. Owner Console
  test/build and subsequent validation stages remain pending.
- **ORG-VAL-015 — H01-R06 unused import correction**: R05 Owner Console typecheck
  reported only `waitFor` unused in `org-management.test.tsx`. R06 removes that
  import after static review of all three R05-modified frontend test files;
  assertions, mocks, Vitest diagnostics, production source and backend/migration
  artifacts are preserved. Owner Console typecheck/tests/build remain pending.
- **ORG-VAL-016 — H01-R07 source-contract assertion correction**: R06 focused
  Console validation passed manifest integrity, typecheck, tests and build.
  Final consolidated SourceContracts failed one of 42 domain/backend tests
  because the R05 source-contract test searched the wrapper for invocation token
  `-TestJsonReport` instead of its valid parameter declaration
  `[string]$TestJsonReport`. R07 updates only that test to distinguish wrapper
  declaration, caller invocation, Vitest JSON-output forwarding, native exit
  code and fail-closed assertions; scripts and production sources are unchanged.
  Owner re-execution of SourceContracts and subsequent stages remains pending.
- **ORG-VAL-017 — H01-R08 additive upgrade failure investigation**: R07 final
  SourceContracts/MemoryHTTP/Console validation passed, but Owner
  `Upgrade/acc01-org-additive-upgrade` exited 1 in ~1.2s with empty stdout and
  only the generic fail-closed stderr line; no upgrade/verification JSON was
  written. Because the previous top-level exception handler discarded the
  exception, exact operation, exception classification, SQLSTATE, transaction
  outcome and current target revision remain unconfirmed; target preservation
  beyond "no success evidence/no migration output" is not claimed. R08 adds
  bounded allowlisted upgrade diagnostics (operation/category/SQLSTATE/
  transaction outcome) while preserving generic fail-closed exit 1, single
  transaction and all migration guards, plus regression coverage; no migration
  SQL/production source changed. Next Owner action is the consolidated read-only
  diagnostic command before any retry; Upgrade/Runtime/DurableHTTP/Restart
  remain pending.
