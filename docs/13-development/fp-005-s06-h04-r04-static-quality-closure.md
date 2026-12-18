# FP005-S06-H04-R04 static quality closure and resume assessment

Status: **FP005-S06-H04-R04_BLOCKED_OWNER_PROTECTED_SOURCE_AND_LINT_POLICY_DECISION**.
Authorized repairs prepared; protected formatting/lint-policy decisions remain.
Date: 2026-12-18. S06-AD-001..065 preserved; no new decision accepted by agent.
Gate A BLOCKED; Production DISABLED; S07/S08/FP006 NOT_STARTED.

## Preserved starting candidate and Owner results

Starting candidate `a3ffda97137529e076c9b38ff02577c44872d19c855b4088f2a01b0681bffc3a`
is preserved byte-for-byte in `docs/fp005-s06-h04-r04-starting-candidate.json`.
`docs/fp005-s06-h04-r04-owner-evidence.json` records the supplied summary:
candidate/bootstrap/reconciliation PASS; SECURITY 20, Lab repeats 42/42;
Stage A 225/22/42 passed; Stage C offline 1039 passed / 19 skipped / 2 warnings,
actual Lab 42 passed, Ruff FAILED 29 findings; later gates NOT_EXECUTED.
Failed Stage C remains failed, not reclassified as a completed successful stage.

Retained cluster 7720300443366457382, ledger fp005_008, snapshot version 2.
Full stage counts 915→1017→1119→1170, preserved historical prefixes, matching
inter-stage hashes and absent fixtures are **Owner-reported**, not newly
verified by the agent. Actual hash values/raw child JSON were not supplied in
this task; no hashes are fabricated. Prior evidence files remain unchanged.

## Classification of all 29 reported findings

Lines below refer to the unchanged R03 starting source, not shifted repair lines.
13 findings across 10 unprotected files are addressed in source; 16 findings in
the eleventh file remain blocked. No Ruff was run to claim a clean result.

| File | Rule / original line(s) | Count | Classification / disposition |
|---|---|---:|---|
| packages/persistence/src/eaag_persistence/fp005_audit.py | F401 / 26 | 1 | H04 compatibility-export expression; retain export, consume private import via public binding |
| packages/persistence/src/eaag_persistence/platform_history.py | UP038 / 144,159 | 2 | H04 product input-check syntax; supported union form only |
| scripts/fp004_final_lab.py | F841 / 421; UP038 / 604 | 2 | H04 harness local assignment + error-type check |
| scripts/fp005_capacity_validation.py | UP038 / 403 | 1 | H04 harness error-type check |
| scripts/fp005_final_capacity.py | UP038 / 125 | 1 | H03 harness error-type check |
| scripts/fp005_final_lab.py | UP038 / 698 | 1 | H03/H04 harness error-type check |
| scripts/fp005_retained_migration.py | F401 / 9; UP038 / 233 | 2 | H04 harness unused stdlib import + error-type check |
| scripts/fp005_validation_resume.py | B033 / 42 | 1 | H04 allowlist duplicated member; set contents unchanged |
| tests/fp005/test_fp004_final_target_contract.py | UP038 / 21 | 1 | R03 AST inspector syntax; keep exact 19-test contract |
| tests/fp005/test_fp005_h04_capacity_architecture.py | I001 / 3 | 1 | H04 import member ordering; all assertions unchanged |
| tests/fp004/test_persistence_contract.py | I001 / 3,174,178,433,439 | 5 | Protected: provenance classified below; no source edit |
| tests/fp004/test_persistence_contract.py | E501 / 41,202,208,210,317,346 | 6 | Inherited historical formatting; no source edit |
| tests/fp004/test_persistence_contract.py | B017 / 270,296,298,402,472 | 5 | Inherited broad exception assertions; preserved, no suppression |

### FP004 provenance and exposure

Authoritative comparison: tracked HEAD
`c6b2561f1adb30ed80b343beecd31d7f393eeef4:tests/fp004/test_persistence_contract.py`,
Git blob `754d66e06bf971cde42f1fec33adf2e21c4a1977`, plus the current H04
S06-AD-059 adaptation diff. Current protected bytes:
`b7909f457d7efdabc52cb4af0a0fa793c4dfa32d364d4ba854712c3257e0cabd`.

- I001: line 3 is inherited top-level ordering; lines 178/439 retain the
  historical fp004-before-eaag ordering, relocated/adapted in the historical
  branch. Lines 174/433 are new final-profile import blocks introduced by H04.
- All six E501 line contents and all five B017 assertion contracts are present
  in the historical version; H04 shifted locations but did not introduce them.
- Accordingly: **14 inherited findings, 2 H04-introduced import-block findings**.
  Separately, **all 16 were exposed to the candidate Ruff gate by R03's restored
  direct publication binding**. Provenance and lint-exposure are distinct axes.
- R04 introduces none of these findings and does not edit the protected file.
  Its test identities, assertions, exceptions, inheritance, skip opt-in,
  fixture behavior and all 19 PostgreSQL cases remain unchanged.

## Per-file semantic preservation and required coverage

| Modified Python source | Kind / exact repair | Semantic assessment | Required coverage / reuse effect |
|---|---|---|---|
| fp005_audit.py | Product; imported callable renamed privately, public reconstruct_management_platform assigned to it | Same callable object, same canonical module import, same compatibility name; no __all__ restriction or removed API | Identity/export regression plus existing S05/interoperability suites; product-source delta is RED |
| platform_history.py | Product; two (str, bytes) tuples become str \| bytes | CPython 3.12 built-in types; same accepted/rejected sequences and short-circuit conditions; no history/digest changes | Empty/nonempty malformed pages, sequence acceptance, existing tamper/boundary tests; RED product delta |
| fp004_final_lab.py | Harness; discard unused cluster result, retain check_admin call; exception union | Same call arguments/order/side effects and exception propagation; result still uses state cluster identity | Source AST proves check remains before empty-database check; independent FP004 19-test preservation still mandatory |
| fp005_capacity_validation.py | Harness; exception union | Both concrete RuntimeError-derived classes remain accepted, other failures still sanitized | Existing harness/adapter negative controls and capacity validation; no isolated workloads executed |
| fp005_final_capacity.py | Harness; exception union and wrapping | Same exception categories/response values | Historical harness source contracts; not authority to execute historical capacity workflow |
| fp005_final_lab.py | Harness; exception union | Same final/adapter error classification | Existing final target/token contracts and final lab execution remain required |
| fp005_retained_migration.py | Harness; remove unused hashlib; exception union | hashlib unused in this module and not a supported harness export; guards remain; no migration reapplication | Existing retained/source contracts and exception-category controls; applied migration hashes unchanged |
| fp005_validation_resume.py | Harness; remove one duplicate fp004_final_lab.py set literal | Frozenset membership and all delta/gate eligibility unchanged | AST allowlist uniqueness/control test; no policy relaxation |
| test_fp004_final_target_contract.py | Test; AST function classes union syntax | Direct method/inheritance inspection unchanged | Existing 10+9 and nested-class negative controls retained |
| test_fp005_h04_capacity_architecture.py | Test; REVISION import before FP005TargetVerifier | Same module, same imported objects, same execution assertions | Full existing architecture/capacity source suite |
| test_fp005_h04_r04_static_quality.py | New test module | Pure/source/mock regression coverage only; no new product entry point | Export identity, page acceptance/rejection, check_admin retention, set uniqueness, exception union equivalence; NOT_EXECUTED |

Import review confirms reconstruct_management_platform is used by
test_s05_audit_persistence.py, test_s06_audit_interoperability.py and
fp005_s06_discovery.py. Deleting it would break a supported compatibility symbol.
No union operands have a custom metaclass/union implementation; exception
classes are concrete RuntimeError subclasses, AST node classes and built-ins.
No Audit architecture, digest, chain-state, authorization, RLS, privilege,
capacity or SQL/wrapper change is made.

## Required Owner decisions — proposals only

### D04-PROTECTED-FORMAT

Approve exactly the review diff
`docs/proposals/fp005-h04-r04-protected-formatting.patch.txt`, bound to the
protected before-hash above. It covers five import blocks and six overlong lines
only. Import ordering is an intentional proposed source change, not presumed
operationally harmless: preserve imported symbols, branches, dependency
availability and all fixture/assertion behavior; validate both controlled
profiles and the original 19 PostgreSQL identities after authorized application.
No application of this diff is performed in R04.

### D04-HISTORICAL-B017

Propose an evidence-bound disposition for **only five inherited B017 sites**:

1. PostgreSQLContracts.test_canonical_platform_history_integrity_and_direct_table_denial:
   assertRaises(Exception) around each direct-table denial tx.run.
2. PostgreSQLContracts.test_real_database_audit_failure_rolls_back_session_and_revocation:
   assertRaises(Exception) around service.login.
3. Same method: assertRaises(Exception) around service.logout.
4. PostgreSQLContracts.test_platform_capability_rejects_mismatched_event_and_forbidden_action:
   assertRaises(Exception) around append capability tx.run.
5. PostgreSQLContracts.test_real_session_write_failure_rolls_back_insert:
   assertRaises(Exception) around service.login after patched add_session.

If approved in a follow-up implementation, the disposition must bind original
HEAD/file hashes, exact accepted formatting delta and resulting file hash,
candidate SHA, Ruff version/config, rule B017, class/method and assertion-body
AST fingerprints (not merely shifting line numbers), and exactly these five
findings. Any new/changed/unmatched finding or protected semantic drift fails
closed. Preserve raw Ruff failure output; distinguish the explicitly accepted
historical findings from a genuinely clean Ruff run. No global/file exclusion,
per-file-ignore or blanket noqa; no assertion/exception weakening. This is a new
lint-gate policy and requires explicit Owner approval. **Not implemented.**

If either proposal is rejected, Owner must specify an alternative preserving
the protected contract. Under current policy, Ruff remains blocked by 16
protected findings; we cannot promise only five remain until formatting is
approved, applied and actually linted.

## Evidence-bound resume assessment (existing policy, not proposed relaxation)

The actual R04 delta includes two product persistence source files. The approved
classifier marks them persistence_security_implementation (RED), even though
the requested repairs are intended to preserve runtime semantics.
`requiresFullSecurityAC=true` and `FULL_SECURITY_A_C_REQUIRED` are retained.
**Existing policy therefore requires full SECURITY → A → C after blocker closure.**

No reuse plan is approved/generated as successful. The failed Stage C is not a
valid successful stage; current prior-evidence reader accepts SECURITY/A only,
not partial Stage C. Its successful offline/live children remain historical
observations, not authorized skips. New/changed tests also require validation.
Do not invoke standalone Stage C on the new candidate with the old Stage A
file: exact-candidate prerequisite must fail.

### Version-2 compatibility review

Current resume reader shape-validates full auditAfter and ledger/candidate
fields, but does **not** fully validate version-2 historicalPrefixAfter,
auditBeforeFull/auditAfterFull relationships, stageExitSnapshots or inter-stage
full-snapshot continuity. The starting manifest's reusable source count is null;
Owner's actual 225 is preserved in new evidence, not silently written into the
historical manifest. No missing verifier check is treated as satisfied.

A future narrower strategy needs D04-RESUME-EXCEPTION, explicitly authorizing:
hash-bound semantic-equivalence treatment of these exact two product edits;
which successful SECURITY/A gates may be reused; whether successful children
of a failed Stage C are eligible at all; mandatory new focused/offline tests;
and a complete version-2 validator before any reuse. It must verify raw evidence
hashes/exits/candidate, 008/cluster identity, no fixtures, genesis/prefix bounds
and preservation, full snapshot continuity SECURITY→A→C→current retained state,
protected/exclusion bindings, exact delta and an Owner-approved plan hash.
No arbitrary source count/ledger argument is authority.
This exception is **not needed** if the existing full-validation path is used,
and is neither implemented nor approved here.

## Authoritative remaining Stage C inventory

From scripts/fp005_owner_validation.py, after actual Lab:

1. Ruff: `-m ruff check` over every candidate Python binding — executed FAILED.
2. Architecture: `scripts/check_import_boundaries.py` — NOT_EXECUTED.
3. Foundation: `--require-jsonschema --require-openapi`, guarded temporary output,
   evidence copy/cleanup and pre/post candidate checks — NOT_EXECUTED.
4. Dependency integrity: `-m pip check` — NOT_EXECUTED.
5. Migration graph: graph() exact fp004_002/fp005_008 heads — NOT_EXECUTED.
6. Final source/candidate integrity: source_integrity() — NOT_EXECUTED.

Finally-stage snapshot evidence is cleanup/reporting, not a substitute for these
gates. Stage C's auditBaseline is acquired after offline preservation and before
the actual Lab child; no earlier full snapshot is invented from that field.
The 19 skips are opt-in PostgreSQLContracts awaiting the independent FP004
target, never PASS. Two TestDatabase collection warnings concern imported
configuration dataclasses with constructors, not current Ruff failure; no
warning filter/class rename/product change is introduced.

## Safe Owner commands and blockers

Current candidate can undergo candidate/bootstrap prerequisite only:

```powershell
& 'E:\Enterprise AI Gateway\scripts\fp005_h04_owner_validation.ps1' -Phase CandidatePreflight
if ($LASTEXITCODE -ne 0) { throw 'Stop and preserve prerequisite evidence.' }
```

Do not run full validation expecting closure while protected decisions remain.
After explicit protected-format/lint-policy decisions and a separately bound
implementation candidate (not automatically this R04 candidate), the existing
full Owner sequence is:

```powershell
& 'E:\Enterprise AI Gateway\scripts\fp005_h04_r03_validation.ps1'
```

It performs candidate/bootstrap, read-only reconciliation and full SECURITY→A→C;
never migration advance, reapplication, reset or reconstruction. Independent
FP004/final/capacity evidence remains separately required.

No Python/pytest/Ruff/auto-fix/validators/Foundation/Docker/PostgreSQL/SQL/
migrations/builds/install ran in this repair. Tests are authored, not passed.
Protected file/pyproject/lint policy untouched. No staging, commit or push.
