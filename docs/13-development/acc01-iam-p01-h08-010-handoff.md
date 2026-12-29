# IAM-P01-H08/010 — AuthorizationCatalog remediation and validation pipeline hardening

Status: **IAM-P01-H08-010_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Gate A **BLOCKED**. Production **DISABLED**. Engineering **NOT ACCEPTED**.
Every statement below distinguishes source-level proof, preserved Owner evidence
and unexecuted validation. H08/010 is the remediation task identifier; the
database revision remains `acc01_008`.

## 1. Owner evidence and preservation

The failed H08/009 candidate SHA-256 is
`3549a886304a6091c7019ce4202d2cf2cbfcc542b54c7a8c965638d3b4076bfc`. Its cycle
report records exit code 0 for SourceIntegrity, Preservation, Application,
Boundaries, Contracts, MemoryHTTP, Domain, Console, AuthorizationContracts,
Preflight and Prepare, then exit code 1 for AuthorizationCatalog. The preserved
preparation diagnostics show status `prepared-not-runtime-validated` with
resources-bound, target-attested, schema-committed, schema-verified,
fixtures-committed, enrollment-committed and artifacts-published — all three
preparation transactions committed — plus backend PIDs 84/95/96 for correlation.
The validator's own stdout carried `{"passed": false, "category":
"ValidationRejected", "sqlstate": null, "rawExceptionExcluded": true}` and exit
code 2; the isolated wrapper's `throw` produced the wrapper-level exit code 1.
This matches the supplied caller chain
`iam-p01-h08-owner.ps1:196` → `iam-p01-isolated-owner.ps1:175` →
`iam_p01_authorization_contracts.py` → exit 2 → wrapper throw (line 176) →
orchestrator stop (line 197), strictly before the success-document parsing.

Only these necessary, non-secret evidence files were read:
`...cycle-c5292ec7f7b84d7380307f2e6d8e7873\report.json`,
`...acc01-iam-p01-validation-543ea4f5bb0e4d1c833dd501431ab6f2\report.json` and the
preserved run's `preparation-diagnostics.json`. No credential file, ownership
file, database or container was accessed; nothing was retried, modified,
recovered or cleaned up. The failed run `nexus-val-42c819d12d6f4ec9be19a4a05c4b87f6`
is now in the upgrade denylist, and the failed candidate is archived:
`docs/acc01-iam-p01-h08-009-source-delta.json` (SHA-256
`3549a886304a6091c7019ce4202d2cf2cbfcc542b54c7a8c965638d3b4076bfc`),
`docs/source-snapshots/iam-p01-h08-009/.../acc01_008_iam_p01_authorization_closure.sql`
(`39a5600bd947f3848307a84e5b9b554de4a0c1494cbdb9651cd43effac63cbc1`) and
`docs/source-snapshots/iam-p01-h08-009/scripts/iam_p01_authorization_contracts.py`
(`1ec199a8ed55a670e771f3b144c27f646d68358c56e1c26f0dbadc4b9c1a13b5`).

## 2. Confirmed root cause (H08-010-RCA-001)

Requirement ID: **H08-010-RCA-001**. The exception class `ValidationRejected`
can only be raised by `require()` inside the catalog path. Prepare and the
source-only AuthorizationContracts stage already exercised every earlier
predicate (candidate binding, Docker verification, reattestation, the H08/009
envelope fix, source-contract fragments), so the failure necessarily originated
in the catalog-only layer added with H08/008: the inherited ACL rules, the
inherited policy comparisons, the inherited function-edge loop, or the
installed-body hash comparison. A line-by-line audit of the complete pinned
migration chain against each of those predicates shows exactly one failing
predicate on a correctly installed 008 catalog:

```text
has_function_privilege('eaag_s02_owner','identity.context_session(text)','EXECUTE') = false
```

inside the inherited function-edge loop (archived 009 validator, edge
`(eaag_s02_owner, identity.context_session(text), eaag_s051_identity_read)`),
raising `ValidationRejected("008-inherited-function-contract")`.

This is not a validator false positive. It is a genuine migration-chain defect
of the same class as the Owner-accepted SRC-003/004 findings:

- `identity.iam_p01_receipt` (006:352–366) and `identity.iam_p01_record_receipt`
  (006:505–529), both SECURITY DEFINER owned by `eaag_s02_owner`, call
  `identity.context_session` (006:356, 006:514) as their definer.
- `governance.iam_p01_execute` (006:985), `governance.iam_p01_emit_audit`
  (006:929), `identity.iam_p01_directory` and `identity.iam_p01_read`, all
  root-owned SECURITY DEFINER participants, call `identity.iam_p01_authenticate`
  as their definer.
- Across every pinned migration 001–008, EXECUTE on `identity.context_session`
  is granted only to `eaag_s051_governance_read` (acc01_001:10),
  `eaag_s051_context`/`eaag_s051_organization_read` (s051_001:27),
  `eaag_s041_identity_cap` (006:537) and `eaag_fp005_approval_owner`
  (fp005_007:13); EXECUTE on `identity.iam_p01_authenticate` is granted only to
  `eaag_fp005_management`/`eaag_s03_identity` (006:685),
  `eaag_s051_organization_read` (006:720) and `eaag_fp005_execution_owner`
  (006:1321). Neither list contains `eaag_s02_owner`, PUBLIC is revoked
  (s051_001:26, 006:684), and the root is not the owning reader role.

Consequences had AuthorizationCatalog not stopped the cycle: the behavioral
PostgreSQL stage would have failed in `iam_p01_execute → authenticate/context_session`
with 42501 — the entire management identity journey (create/update/suspend/
reactivate/session-revoke/membership) is unreachable without these grants on
every 001–008 install. The defect was never caught earlier because no prior
cycle ever executed the management root: H05/H06/H07/H08-008 targets all failed
before the behavioral stage, and the inherited edge contract itself was new,
unexecuted tooling.

Why the earlier layers passed in the same process: all 36 historical ACL rules
match the installed catalog (each was re-verified against its grant line,
including the H08-OP-014/015 inversions), all 12 supplemental rules of the 009
validator match, and all five policy comparisons match — the pinned parser
(`policy_tree`) strips text casts, flattens AND groups and normalizes `IN` to
`= ANY`, which the repository's own unit tests already prove for PostgreSQL 17
deparsed forms; a new regression exercises those normalizations directly
(§6). The historical `audit_review` capability signature was also re-verified
argument-by-argument (16 parameters, matching fp005_008's own applied
postcondition string) — an initial suspicion of a parameter-count mismatch was
disproved by exact counting and is now pinned by a regression.

## 3. Implemented remediation (smallest correct change)

**H08-010-SRC-005/006** — the unaccepted 008 successor is amended (not the frozen
001–007 chain, which is hash-pinned and untouched) with exactly two grants and
two postcondition conjuncts:

```sql
GRANT EXECUTE ON FUNCTION identity.context_session(text),
 identity.iam_p01_authenticate(text) TO eaag_s02_owner;
```

plus, inside the existing `DO $postconditions$` block:

```sql
 OR NOT has_function_privilege('eaag_s02_owner','identity.context_session(text)','EXECUTE')
 OR NOT has_function_privilege('eaag_s02_owner','identity.iam_p01_authenticate(text)','EXECUTE')
```

The predecessor DO block is unchanged, so a 007→008 (or 006→007→008) upgrade
still applies cleanly and the grants exist only after the successor commits.
No function body, trigger, policy, role, table privilege, search_path or owner
changes; the two projections are data-free session reads owned by
`eaag_s051_identity_read`, so the grant conveys no capability to any runtime
login (all NOLOGIN role rules remain enforced). The 008 SQL hash pins are
updated in `iam-p01-authorization-sources.json` and `migration-sources.json`;
006/007 pins are byte-identical. Amending the never-accepted 008 successor
follows the established H08/008→009 pattern (only frozen history and archived
candidate manifests are immutable); no previously accepted migration history is
modified, so no Owner approval boundary is crossed.

**Validator coverage gaps fixed (H08-010-VAL-001/002):**
- The pinned V2 edge inventory omits the root→authenticate leg (it is
  hash-pinned in the historical diagnostic manifests and cannot be edited);
  `ROOT_SESSION_EDGES` adds both root legs in the validator without touching the
  pinned inspector.
- Two supplemental ACL rules (`H08-008-OP-005/006`) verify both grants at the
  ACL layer as well, so the defect is now detected by two independent layers.

## 4. Diagnostic hardening (H08-010-DIAG-001)

`iam_p01_authorization_contracts.py` now records every catalog check under a
stable identifier and persists a sanitized inventory to
`authorization-catalog-diagnostics.json` inside the run directory on both
failure and success (append-only `attempts` with `attemptIndex`):

- Envelope, attestation/binding, ACL (per matrix rule id), policy (per
  `H08-POLICY-xxx`), function edges (`H08-010-FEDGE-01..42`), installed bodies
  (`H08-010-BODY-<function>`), plus `H08-010-UNKNOWN` for unexpected exceptions.
- Each failure records: check id and group, safe expected value, safe observed
  value (or expected/observed hashes for bodies), exception category, SQLSTATE,
  repository source path/line, run id, candidate SHA-256, revision, read-only
  and production-disabled flags, and the completed-check inventory up to the
  failure.
- Excluded by construction: passwords, tokens, connection strings, SQL
  parameter values, raw exception messages, database records. Only structural
  categories, fixed reference strings, booleans, role/schema/function names and
  hashes are emitted; a regression proves a secret-bearing exception message
  cannot reach the file.
- The process stdout failure summary now includes the diagnostics path and its
  SHA-256 when the file exists. Exit codes and the success-document schema are
  unchanged (the success document adds only `diagnosticsFile`).
- `iam-p01-isolated-owner.ps1` prints the diagnostics path and integrity hash
  before throwing on failure; `iam-p01-h08-owner.ps1` records
  `diagnosticsPath`/`diagnosticsSha256` on the AuthorizationCatalog stage result
  before any termination decision, so the cycle report preserves them even on
  failure; the success-document validation now also requires `diagnosticsFile`;
  the Seal allowlist covers the new evidence file.

## 5. Preventive review matrix (stages after AuthorizationCatalog)

| Stage | Entry point | Binding/attestation | PG assumptions | Confirmed defects found | Diagnostic coverage | Regression coverage | Remaining runtime-only uncertainty |
|---|---|---|---|---|---|---|---|
| SQLRegression | `iam_p01_h06_sql_validation.py` | run candidate + revision acc01_008 + checkpoint | to_regprocedure signatures (16/12-arg verified); policy_form on PG17 deparsed forms | none | stage report + checks list | pinned unit tests for forms; owner-envelope checks; live policy-row evaluation needs DB | live parser/policy-row execution, private-helper denials under real logins |
| AuditReview | `iam_p01_isolated_owner.audit_review` | run binding incl. revision 008 | `fp005_append_management` 16-arg signature re-verified exactly | none (suspected arg-count mismatch disproved) | audit-review.json incl. installed bodies | new signature-pin regression; envelope/pins | Owner body-hash review; live chain integrity |
| PostgreSQL | `iam_p01_postgresql_validation.py` | IsolatedRun + current candidate + prepared/upgraded checkpoint + verify_all + reattest | port 5432/listen_addresses container check (H08/008 fix retained) | would have failed on the missing session grants (fixed by §3) | sanitized failure diagnostic (H08/008) + stage report | enrollment/atomicity/fence scenario sources; session-grant callers now covered by catalog regressions | full behavioral suite, MVCC fence orderings, fixtures — Owner execution |
| Start/Restart/RestartValidation | `iam_p01_isolated_runtime.py`, `iam_p01_restart_validation.py` | attestation revision acc01_008 + process state binding | none catalog-specific | none | runtime-process.json, restart-validation.json | source pins in existing tests | process lifecycle, persisted identity after restart |
| DurableHTTP/Browser | `iam_p01_durable_probe.py`, `iam-p01-browser-validation.mjs` | runtime state + attestation | none catalog-specific | none (login uses management EXECUTE on authenticate, granted) | durable-http.json, browser-journeys.json | existing journey sources | live HTTP/browser journeys |
| Seal | `iam-p01-isolated-owner.ps1` Seal | full current-candidate evidence set incl. new diagnostics file | none | none | sealed-evidence.json | source-pin regressions | hash verification at Owner execution |

Cross-cutting findings: the 009 validator's aggregate-only failure output
(fixed by §4); the edge-inventory gap for root→authenticate (fixed by §3);
inconsistent body normalization between `audit_review` (CRLF/whitespace-strip
for a manually-approved platform body hash) and the 008 body review (exact
source-byte hash) was reviewed and is intentional — both are pinned by tests
and operate on different objects; no other duplicated catalog verification or
fixed-mock concealment was found beyond the mock-scalar envelope tests already
superseded by the H08/009/H08/010 fake-port suites.

## 6. Regression coverage inventory (authored; NOT executed)

`tests/identity/test_iam_p01_h08_010.py` (auto-discovered by the Application
gate's `test_iam_p01_h08*.py` pattern):

| Area | Test |
|---|---|
| Exact H08/009 defect | Grant/owner/USAGE model parsed from the whole pinned chain proves `eaag_s02_owner` holds the session grants only in the fixed chain; snapshot-008 comparison; all six root-owned caller→callee references in 006 |
| Exact failure reproduction | The archived 009 validator module (loaded from the snapshot, ROOT rebound to the repository) is executed against the 009-chain model and reproduces `ValidationRejected("008-inherited-function-contract")` at the context_session edge |
| Fixed chain | Full `run_catalog_checks` passes with the complete inventory (48 ACL, 5 policy, 42 edges, bodies, envelope, historical) and a passed diagnostics attempt |
| Defense in depth | Removing only the context_session grant fails first at ACL rule `H08-008-OP-005`; wrong owner fails at edge `H08-010-FEDGE-07` with expected/observed owner |
| Body drift / missing object | Tampered body fails with expected/observed hashes; missing signature records exception category without raw text |
| Envelope denial | `AuthorizationDenied` recorded sanitized (category only) with source location; secret exclusion asserted |
| Binding / attempts | Stale candidate fails `H08-010-BIND-001`; two failures accumulate `attemptIndex` 1,2 |
| Integration | `catalog()` through patched IsolatedRun/verify_all produces the unchanged success schema plus `diagnosticsFile`, executes `SET TRANSACTION READ ONLY` and rolls back (read-only enforcement) |
| Pipeline hardening | PowerShell capture-before-throw, Seal allowlist, success-document `diagnosticsFile` requirement; `audit_review` 16-arg signature pinned against fp005_008; supplemental rules cover both grants |
| Pinned parser | `policy_tree`/`policy_form` proven on PG17 deparsed forms for the four expression policies and the v2 form |

Updated existing suites: `test_iam_p01_h08.py` (132-path inventory),
`test_iam_p01_preservation.py` (new 008 pin `11f324eb...`, 009 archive and both
snapshots pinned at their original hashes), `test_iam_p01_h08_constraint_contracts.py`
(tracker-aware inherited-contract tests now also assert the persisted
diagnostics). All fixed-chain ACL/policy/edge expectations in the model are
derived by parsing the real migration sources; table/column/sequence privileges
and the five policy rows are curated fixtures verified line-by-line in §2/§5.
Tests that still require real PostgreSQL and remain unvalidated: every
behavioral stage in §5, live deparsed-text equality beyond the pinned parser's
proven grammar, and actual MVCC fence behavior.

## 7. Changed-file inventory and candidate integrity

| File | Change |
|---|---|
| `deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql` | Two exact session-projection grants + two postcondition conjuncts; bodies unchanged (`11f324eb5d6039e209db05089ded447a2198bd2c4793275c1425f56414e92160`) |
| `deployments/local/acc01/iam-p01-authorization-sources.json` | 008 successor hash pin updated |
| `deployments/local/acc01/migration-sources.json` | 008 row hash updated; 001–007 pins byte-identical |
| `scripts/iam_p01_authorization_contracts.py` | Structured diagnostics, root-session edges, supplemental ACL rules, guarded checks; success schema preserved |
| `scripts/iam_p01_isolated_owner.py` | H08/010 inventory contract (132 paths, 009 predecessor pins), snapshot pins |
| `scripts/iam-p01-isolated-owner.ps1` | Diagnostics evidence capture before throw; Seal allowlist |
| `scripts/iam-p01-h08-owner.ps1` | Stage-result diagnostics path/hash before termination; success-document `diagnosticsFile` requirement |
| `scripts/acc01-iam-p01-owner-validation.ps1` | Inventory status/schema/count expectations |
| `tests/identity/test_iam_p01_h08_010.py` | New regression suite (§6) |
| `tests/identity/test_iam_p01_h08_constraint_contracts.py` | Tracker-aware inherited-contract tests with persisted-diagnostics assertions |
| `tests/identity/test_iam_p01_h08.py` | Inventory count 132 |
| `tests/identity/test_iam_p01_preservation.py` | Current 008 pin + 009 archive/snapshot pins |
| `docs/13-development/acc01-iam-p01-h08-010-handoff.md` | This handoff |
| `docs/13-development/acc01-iam-p01-handoff.md` | Current-direction update |
| `docs/13-development/open-issues-and-validation.md` | H08/010 record; H08/009 marked superseded |
| `docs/acc01-iam-p01-source-delta.json` | Authoritative H08/010 candidate manifest (132 rows: 15 changed + 117 preserved; inventory self-excluded) |
| `docs/acc01-iam-p01-h08-009-source-delta.json` (new archive) | Failed H08/009 candidate manifest, original hash |
| `docs/source-snapshots/iam-p01-h08-009/...` (new archives) | Pre-amendment 008 SQL and pre-rework validator at their original hashes |

The candidate fingerprint is the SHA-256 of `docs/acc01-iam-p01-source-delta.json`
and is reported by the SourceIntegrity stage; it is intentionally not embedded in
this hash-pinned handoff. Migration inventory and hash pinning were synchronized:
`_verified_sources()`, the successor manifest, the aggregate inventory, the frozen
001–007 digests and the preserved V2 diagnostic pins are all consistent with the
rebuilt manifest. Nothing was pushed or published to GitHub.

## 8. Exact next Owner command — supplied, NOT executed

No validation cycle was performed in this task. When the Owner separately elects
to validate the completed source, run from the repository root in an Owner
PowerShell session:

```powershell
& .\scripts\iam-p01-h08-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-010-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd' `
  -RuntimeStages
```

This creates a **new** private parent and a fresh 008 run; it does not continue
the failed H08/009 run (denylisted; `-RunDirectory` must not point at it). The
exact approved image must already exist locally. With `-Upgrade` the same command
selects a separately new 007→008 baseline/run; `-Upgrade -UpgradeFrom acc01_006`
selects the historical chain. If AuthorizationCatalog or any later stage fails,
the cycle report and the run directory now retain the structured diagnostics file
with its hash — read it before deciding anything; do not retry the stage on the
same target, and do not run cleanup. Owner approvals (Audit body-set hash,
platform body hash, database bound, browser executable) remain interactive and
unautomated.

## 9. Remaining risks, uncertainties and boundaries

- No tests, validators (including foundation validation), SQL, Docker commands,
  migrations, runtime, Owner scripts, recovery or cleanup were executed. A
  `py_compile` syntax check of the changed Python files was run as authoring
  hygiene only; it executes no test or module logic.
- The root-cause localization rests on complete source-level elimination
  (Prepare/source-stage coverage of every earlier predicate plus line-by-line
  verification of every ACL, policy and edge expectation) and on the archived
  009 validator reproducing the failure against a source-parsed 009 catalog
  model — not on a per-predicate live catalog capture, which the aggregate-only
  009 output did not preserve. The H08/010 diagnostics make any future
  disagreement immediately visible per check.
- The curated table/column/sequence privileges and policy deparsed fixtures in
  the regressions are source-verified but static; live catalog drift beyond
  them fails closed and is surfaced by the diagnostics.
- Live behavioral stages (PostgreSQL suite, DurableHTTP, restart, Browser,
  MVCC fence orderings) remain entirely unexecuted; the session grants fix the
  known 42501 blocker on the management root path, but no runtime success is
  claimed or implied.
- No change touches frozen migrations 001–007, the pinned diagnostic
  inspector, RLS, roles, attestation, hash verification or commit boundaries;
  no approval boundary remains open for the confirmed defect class.

Final source status: **IAM-P01-H08-010_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
This is not engineering acceptance or runtime validation.
