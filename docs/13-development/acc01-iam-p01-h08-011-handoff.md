# IAM-P01-H08/011 — Offline regression closure and candidate quality gate

Status: **IAM-P01-H08-011_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION**.
Gate A **BLOCKED**; Production **DISABLED**; Engineering **NOT ACCEPTED**.
Owner runtime validation (Docker, live PostgreSQL, migrations, runtime/HTTP/
browser, cleanup) remains mandatory and **was not executed**. H08/011 is the
remediation task identifier; the database revision remains `acc01_008`.

## 1. Authoritative H08/010 evidence and preservation

Failed H08/010 candidate SHA-256:
`91a485677bfdcddaf25a0bb3107228f8b034fc55d505d74ca490429f973b2cb3`.
Owner's cycle `iam-p01-h08-cycle-43936bb93b264339b1d2669212ca4a51` records
SourceIntegrity exit 0, Preservation exit 0, Application exit 1; Preflight,
Prepare, AuthorizationCatalog and runtime stages were not reached and no
isolated run directory exists. Application evidence
`acc01-iam-p01-validation-e49943dfde414b029968469add09debc` records eight groups
exit 0 and `h08-successor-and-policy-contracts` exit 1: 76 tests, 71 passed,
2 failures, 3 errors (0.564 s).

Only the non-secret report and test stderr files were read. No credential was
read. Historical manifests/evidence remain byte-identical and untouched:
H08/008 and H08/009 archives/snapshots, the H08/010 evidence directories,
preserved runs and old diagnostic snapshots. New archives created before
remediation (original bytes/hashes):
- `docs/acc01-iam-p01-h08-010-source-delta.json` (`91a48567…`, copied from the
  working manifest before changes)
- `docs/source-snapshots/iam-p01-h08-010/scripts/iam_p01_authorization_contracts.py`
  (`3b1125ff4e84a481efbb2515b07aef247df74cbf27f6c089a323b920a0e3ca7e`)
- `docs/source-snapshots/iam-p01-h08-010/tests/identity/test_iam_p01_h08_010.py`
  (`42d1c2b2a62dd3bd9b248f2eef32dd0aa55918b1168acbb325fa1ca51524edbf`)
- `docs/source-snapshots/iam-p01-h08-010/tests/identity/test_iam_p01_h08_constraint_contracts.py`
  (`3a36e1e0edc367985e8baa34cb3beed2495ee1a53ee1a9493b62ff45ea0526f2`)

No H08/010 run ID is invented. Offline evidence is stored separately from
historical deployment evidence in
`C:\Users\user\AppData\Local\Temp\opencode\iam-p01-h08-011-offline-7763d00a571f4c69a32af95923fcd7a0`
(baseline/fixed test logs, targeted logs, wrapper Application report and
per-gate wrapper evidence paths). Historical H08/008→010 files were not edited.

## 2. Confirmed root cause per failure and classification

All five were investigated against the unchanged H08/010 source and reproduced
before remediation (exact baseline output in the offline evidence). None is a
production authorization or exact-body-verification defect.

| ID | Failing test | Confirmed origin | Classification |
|---|---|---|---|
| DEF-001 | `test_binding_failure_and_attempt_accumulation_diagnostics` | `record()` correctly persists the failure diagnostic, then raises `ValidationRejected("008-new-current-run-required")`. The test invoked it without `assertRaises`, so the expected rejection surfaced as a test error. Fail-closed behavior and attempt persistence were already correct. | Test expectation (missing exception capture) |
| DEF-002 | `test_catalog_integration_success_document_and_read_only_enforcement` | `CatalogConnection` returned `prosrc = model.bodies.get(name)`, where `model.bodies = expected_bodies(sql)` is a dict of SHA-256 hex digests. Production `authorization_body_review` hashes `row["prosrc"]`, so the fixture made it hash the digest string instead of the raw dollar-quoted body. Same root cause as DEF-003. | Test fixture (`prosrc` representation) |
| DEF-003 | `test_fixed_chain_passes_every_catalog_check_and_records_inventory` | Same fixture defect as DEF-002; all four body checks drifted from the first (`audit.iam_p01_touch_integrity_fence`). Production exact-byte extraction/hash comparison is correct. | Test fixture (`prosrc` representation) |
| DEF-004 | `test_audit_review_signature_matches_installed_platform_capability` | Regex ran over raw Python source across two adjacent string literals. The runtime expression is a single concatenated string `audit.fp005_append_management(text,text,timestamptz,text,text,text,text,text,text,text,text,text,text,text,text,text)` (16 args); raw regex captured `timestamptz,""text`. No production change. | Test extraction defect |
| DEF-005 | `test_inherited_acl_failure_stops_before_function_checks_and_records_diagnostic` | Production diagnostic helper `guarded()` recorded only failures; it never called `tracker.passed(check_id, group)` when a wrapped sub-stage returned successfully, so completed `H08-010-ACL-000` was absent from `checksPassed`. | Diagnostic implementation (production `scripts/iam_p01_authorization_contracts.py`) |

### Exact localized values

- DEF-001: rejection reason `008-new-current-run-required`; persisted attempt
  fields: `attemptIndex` 1 then 2, `status="failed"`, `failedCheck.id=
  "H08-010-BIND-001"`, expected `{"runIdNotPreserved": true,
  "candidateMatchesCurrent": true}`, observed `{"runIdNotPreserved": true,
  "candidateMatchesCurrent": false}`, `checksPassed=[]`. No production change.
- DEF-002/003: production `authorization_body_review` computes
  `sha256(row["prosrc"].encode("utf-8"))`; `expected_bodies(sql)` hashes the
  exact raw body bytes between `AS $$` and `$$;` in each `CREATE [OR REPLACE]
  FUNCTION audit.iam_p01_*`. Under the old fixture all four observed hashes were
  SHA-256 of the expected hash's hex string; first failure identity
  `audit.iam_p01_touch_integrity_fence` expected
  `a868f3b6341d1475491780e25e8b9e77151ef91a84baa5804fd0318545f26b98`, observed
  `736c5a2d030df2ab981719ba31e38495f977a3ce27e9eaf3fc36f7c7f4004f06`; other
  functions: `audit.iam_p01_integrity_block_fence` expected `94d031b0…`, observed
  `fe097b5f…`; `audit.iam_p01_integrity_status_serializable` expected `71ca0a19…`,
  observed `9afbe65d…`; `audit.iam_p01_append_scoped` expected `bc8d2c0b…`, observed
  `1ab96554…`. No production change; exact comparison preserved.
- DEF-004: runtime AST-constant string equals the `fp005_008` pinned SQL literal
  exactly; arguments split to 16: `text,text,timestamptz` + 13 × `text`. No
  production signature or source changed.
- DEF-005: `guarded()` returned `action()` directly in the success path; now
  records `tracker.passed(check_id, group)` after successful return. All
  failure paths still record `tracker.failed(...)` and re-raise; ordering is
  unchanged.

## 3. Implemented remediation (smallest supported changes)

- `scripts/iam_p01_authorization_contracts.py`: in `guarded()`, capture the
  action result, record `tracker.passed(check_id, group)` only after a normal
  return, then return the result. Exception path is byte-for-byte behaviorally
  identical (sanitized `tracker.failed`, re-raise). No change to any predicate,
  ACL/policy/edge check, expected body extraction or hash, diagnostics schema,
  binding, SQL text, or exit behavior.
- `tests/identity/test_iam_p01_h08_010.py`: added `function_body_texts(sql)`
  raw-body extraction and `CatalogModel.body_texts`; `CatalogConnection` now
  returns raw `prosrc` text while `model.bodies` remains expected digests. The
  binding test wraps `record(..., False, ...)` in `assertRaises(ValidationRejected)`
  and asserts the rejection reason, persisted attempt fields and empty passes.
  The signature test parses the Python source through `ast`, extracts the
  semantic concatenated SQL constant, finds `to_regprocedure('…')`, checks no
  embedded quotes, matches the pinned `fp005_008` literal exactly and asserts
  16 arguments (first four types). Fixed-chain inventory counts updated to
  include the five `guarded()` sub-stage completion markers (`acl` 49, `policy`
  6, `bodies` 2+4, `envelope` 1, `historical-participants` 1, `function-edges`
  42); asserts markers by id and `failedCheck is None`.
- `tests/identity/test_iam_p01_h08_constraint_contracts.py`: asserts the exact
  completed inventory is `["H08-010-ACL-000"]` and `failedCheck.id=="H08-OP-001"`
  before policies/edges are reached; proves stop-before-function-checks ordering.
- Inventory/status synchronization only: `scripts/iam_p01_isolated_owner.py`
  (`P01_INVENTORY_STATUS`, `iam-p01-h08-011-source-v1`, 137 paths, 010
  predecessor archive/snapshot pins, truthful execution flags),
  `scripts/acc01-iam-p01-owner-validation.ps1` (same schema/status/count/flags),
  `tests/identity/test_iam_p01_h08.py` (137 count),
  `tests/identity/test_iam_p01_preservation.py` (new 010 archive/snapshot pins;
  prior pins retained), handoff/open-issues docs, manifest.

## 4. Changed-file inventory and justification

| File | Change / justification |
|---|---|
| `scripts/iam_p01_authorization_contracts.py` | DEF-005 production diagnostic fix: `guarded()` records successful sub-stage completion; no security predicate changed |
| `tests/identity/test_iam_p01_h08_010.py` | DEF-001..004 test fixes: capture expected rejection; raw body fixture; semantic AST signature extraction; updated completion-marker counts |
| `tests/identity/test_iam_p01_h08_constraint_contracts.py` | Strengthened exact completion inventory and fail-closed ordering assertion for DEF-005 |
| `scripts/iam_p01_isolated_owner.py` | H08/011 inventory contract (137 paths, status/schema, predecessor sha, truthful `testsExecuted`/`offlineValidationExecuted`, offline still false runtime, snapshot pins) |
| `scripts/acc01-iam-p01-owner-validation.ps1` | Matching inventory schema/status/count/execution flags |
| `tests/identity/test_iam_p01_h08.py` | Inventory count 137 |
| `tests/identity/test_iam_p01_preservation.py` | Pin H08/010 failed archive + 3 pre-fix snapshots; retained 008/009 pins |
| `docs/13-development/acc01-iam-p01-h08-011-handoff.md` | This evidence/quality-gate handoff |
| `docs/13-development/acc01-iam-p01-handoff.md` | Current status/direction |
| `docs/13-development/open-issues-and-validation.md` | H08/011 closure/RCA entry; H08/010 history retained |
| `docs/acc01-iam-p01-source-delta.json` | Authoritative H08/011 manifest (137 = 10 changed + 127 preserved; self excluded) |
| `docs/acc01-iam-p01-h08-010-source-delta.json` | New preserved archive of failed 010 manifest |
| `docs/source-snapshots/iam-p01-h08-010/scripts/iam_p01_authorization_contracts.py` | New preserved pre-fix production snapshot |
| `docs/source-snapshots/iam-p01-h08-010/tests/identity/test_iam_p01_h08_010.py` | New preserved pre-fix test snapshot |
| `docs/source-snapshots/iam-p01-h08-010/tests/identity/test_iam_p01_h08_constraint_contracts.py` | New preserved pre-fix test snapshot |

No migration 001–008 SQL, source manifest/manifest-pinned body, accepted
inventory, envelope verifier, authorization-contract static rule, or other
production check was changed. In particular the H08/010 `identity.context_session`
/ `identity.iam_p01_authenticate` root grants and 008 SQL hash
`11f324eb5d6039e209db05089ded447a2198bd2c4793275c1425f56414e92160` are retained.

## 5. Offline validation execution results

Evidence directory:
`C:\Users\user\AppData\Local\Temp\opencode\iam-p01-h08-011-offline-7763d00a571f4c69a32af95923fcd7a0`.
All commands ran with `PYTHONDONTWRITEBYTECODE=1`, `PYTHONNOUSERSITE=1`,
`PYTHONHOME` unset, `PYTHONPATH=packages/domain/src;packages/application/src;packages/persistence/src;packages/identity-adapters/src;packages/policy-engine/src;apps/control-plane/src`
using `.venv-fp005\Scripts\python.exe` or `pwsh -NoProfile -File
scripts\acc01-iam-p01-owner-validation.ps1 -OwnerRun -Stage <Stage>` (only
verified offline stages; the full H08 runtime orchestrator was never run).

### Before remediation (unchanged H08/010 source)

Command: `python -B -m unittest discover -s tests/identity -p test_iam_p01_h08*.py -v`
Result: exit 1; `Ran 76 tests`, `FAILED (failures=2, errors=3)` —
- ERROR `test_binding_failure_and_attempt_accumulation_diagnostics`:
  `isolated_validation.ValidationRejected: 008-new-current-run-required`
  (`scripts/iam_p01_authorization_contracts.py:119`)
- ERROR `test_catalog_integration_success_document_and_read_only_enforcement`:
  `ValidationRejected: 008-installed-body-source-drift` (`:298`)
- ERROR `test_fixed_chain_passes_every_catalog_check_and_records_inventory`:
  same `008-installed-body-source-drift`
- FAIL `test_audit_review_signature_matches_installed_platform_capability`:
  `…timestamptz,""text,…` vs `…timestamptz,text,…`
- FAIL `test_inherited_acl_failure_stops_before_function_checks_and_records_diagnostic`:
  `'H08-010-ACL-000' not found in []`

### After remediation

1. Five targeted tests (each run individually; exit 0): binding failure/diagnostic
   accumulation; catalog integration read-only success document; fixed chain full
   inventory; audit-review semantic signature; inherited-ACL stop + diagnostic.
   Files: `targeted-fixed-1..5-*.stderr.txt`, `targeted-fixed-exit-codes.txt`.
2. Complete h08 regression group
   (`python -B -m unittest discover -s tests/identity -p 'test_iam_p01_h08*.py' -v`):
   **Ran 76 tests … OK**, exit 0 (`fixed-h08-group.stderr.txt`).
3. Complete canonical wrapper Application stage (`pwsh -NoProfile -File
   .\scripts\acc01-iam-p01-owner-validation.ps1 -OwnerRun -Stage Application`):
   **exit 0**, evidence `C:\Users\user\AppData\Local\Temp\opencode\acc01-iam-p01-validation-858bd6e7c7a3470889d77cbfb68c3ca2`,
   `report.json` status `passed`, sourceInventorySha256 `613bd2547304e47571868b99bef98a3987442708d5c3cd6f8b075726914f29ee`
   (interim pre-final manifest; final manifest rerun evidence in §7). All nine
   groups exit 0 and `OK`:

   | Group | Tests | Exit |
   |---|---:|---:|
   | Application (`test_iam_p01_directory.py`) | 10 | 0 |
   | management-command-contracts | 4 | 0 |
   | iam-audit-capacity-contracts | 4 | 0 |
   | postgresql-root-negative-boundaries | 4 | 0 |
   | isolated-owner-plan-dispatch | 7 | 0 |
   | h06-preparation-and-capability-regressions | 14 | 0 |
   | h06-sanitized-diagnostic-regressions | 9 | 0 |
   | h07-enrollment-permission-and-atomicity | 6 | 0 |
   | h08-successor-and-policy-contracts | 76 | 0 |

   Total 134 Application-group tests, all OK.
4. Remaining verified offline source gates through the canonical wrapper (each
   exit 0; report files under evidence dirs):
   - SourceIntegrity → `acc01-iam-p01-validation-e7c070e86854411a87c4b156b28d7bb6`
   - AuthorizationContracts → `acc01-iam-p01-validation-9fc69855839d40afb9ab6850a469cfd8`
   - Preservation → `acc01-iam-p01-validation-f710308caa924312a4702b7093e3032a`
   - Boundaries → `acc01-iam-p01-validation-384f31e1150541d7b55992e21cc04d0a`
   - Contracts → `acc01-iam-p01-validation-a8e1362982c64f07b5ad0d96188a267e`
   - MemoryHTTP → `acc01-iam-p01-validation-c08123e54bc449188af7b921eed5d6fc`
   - Domain → `acc01-iam-p01-validation-3646af93ea7f41ea871b4867bb800404`
   - Console (typecheck, test, build) → `acc01-iam-p01-validation-4da1e107ea9841cb85537f365f2984fb`

No test was skipped, xfailed, deleted, weakened or replaced by a mock success
value. No production predicate was relaxed.

## 6. Security invariant review

- Fail-closed `require()`/`record()` and all `ValidationRejected` reasons remain
  unchanged; DEF-001 only taught the test to expect the deliberate rejection.
- Exact body verification still hashes raw `prosrc` bytes/source extraction; only
  the fixture was corrected to supply raw text instead of a digest.
- Authorization-envelope verifier, root session-projection grants, SQL 008,
  RLS/FORCE RLS, role isolation, SECURITY DEFINER search paths, target
  attestation, candidate fingerprint binding, read-only catalog transaction,
  diagnostics sanitization/fail-closed, historical failed-run denylist and
  Production-disabled flags are unchanged.
- The only production behavior change is recording successful sub-stage
  completion in `guarded()`; failure persistence and stop-before-next-layer
  ordering are asserted by regressions (ACL failure persisted; policies/function
  query not reached).
- No Docker, live PostgreSQL, SQL execution, migrations, runtime server, browser
  runtime, recovery/cleanup, credential read, Git push or engineering acceptance
  was performed. Gate A remains BLOCKED; Production DISABLED.

## 7. Candidate inventory, final revalidation and next Owner command

Manifest: `docs/acc01-iam-p01-source-delta.json`, schema
`iam-p01-h08-011-source-v1`, status
`IAM-P01-H08-011_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION`,
132 predecessor paths + 5 H08/011 archive/handoff paths = **137 total task paths**
(10 changed + 127 preserved, inventory self-excluded). The manifest records
`testsExecuted: true`, `offlineValidationExecuted: true`,
`runtimeValidationExecuted: false`, `runtimeAcceptanceGranted: false`,
`engineeringAcceptanceGranted: false`, `productionAllowed: false`. It pins the
H08/010 failed candidate at `91a48567…` and retains previous archive pins.
The final candidate SHA-256 is the SHA-256 of this manifest, emitted by the final
SourceIntegrity wrapper run (the value is intentionally not embedded in this
handoff/store because the handoff is itself a manifest row; the final response
and final offline evidence report record it). After the final manifest rebuild,
integrity/preservation and all applicable offline Application/source gates are
re-executed against the final manifest and their evidence paths/exit codes are
appended to the offline evidence directory (separate from historical evidence).

Next Owner command (runtime validation; **not executed**; requires the approved
image locally and a new private parent; do not continue the failed H08/010 run):

```powershell
& .\scripts\iam-p01-h08-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-011-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd' `
  -RuntimeStages
```

For a real 007→008 baseline use `-Upgrade`; for the historical chain use
`-Upgrade -UpgradeFrom acc01_006`, each with a separate new parent.

## 8. Remaining runtime-only uncertainties

- Docker image/target attestation, fresh 001–008 installation and 007→008 /
  006→007→008 upgrades against live PostgreSQL.
- Actual live ACL/RLS/MVCC behavior, `identity.context_session` and
  `identity.iam_p01_authenticate` grants on the real catalog, PostgreSQL
  17.7 deparser/body representation as executed by the server, protected
  behavioral regressions, Audit chain/outbox, capacity admission and seals.
- Runtime HTTP, restart/revocation persistence, DurableHTTP and browser journeys.
- Real catalog drift beyond the curated/source-derived fixtures; any such drift
  is expected to fail closed and be surfaced by the structured diagnostics.
- Owner approval of Audit bodies/hashes, database-size bound and browser
  executable; Gate A/BLOCKED, Production DISABLED, engineering acceptance NOT
  ACCEPTED. No runtime success is claimed.
