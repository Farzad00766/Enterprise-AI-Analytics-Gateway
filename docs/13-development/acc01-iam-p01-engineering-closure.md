# IAM-P01 Engineering Closure Report

**Engineering status:** `IAM-P01_ENGINEERING_COMPLETE_PENDING_FINAL_OWNER_ACCEPTANCE`

This is engineering-only evidence on synthetic, newly created task-owned targets.
It is not official Owner acceptance. Gate A remains BLOCKED, Production remains
DISABLED, and Owner acceptance has not been granted.

- Final candidate: `docs/acc01-iam-p01-source-delta.json`
  SHA-256 `2d2604adea3d615700c22d2a50943ee2d5559e5c91720bf9178ebd8f4278b467`
  (25 changed rows, 220 preserved rows, 245 task paths; predecessor
  `docs/acc01-iam-p01-h08-017-source-delta.json` remains
  `118b03804b0614045acf913ef38ccc0eb8283364e5d806c507cf9fa854f86ef9`).
- Baseline commit: `9ce8e8944783296704c2366d16ebf4ff8ef666a6`.
- Target revision: `acc01_008`.
- Pinned PostgreSQL image:
  `postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd`.
- Reviewed Browser: `msedge.exe`, SHA-256
  `1a7fa2bbad9290770f9dd025122066455ebb41bc960ae8951168d0db9082de33`.
- This report supersedes earlier H08 handoff statements that Foundation validation
  debt remained unresolved. The earlier handoff files remain historical records
  and were not rewritten.

## 1. Foundation remediation

All 324 Foundation validation errors were resolved without modifying historical
snapshots or predecessor manifests.

- Added explicit archive contract `docs/historical-archive-integrity.json`
  (SHA-256 `68724e2d16785476d9f388c7c7eedcb93c88e8ca0dfb173dadedc545f507a497`):
  10 snapshot roots, 79 pinned snapshot files, and 14 pinned historical IAM
  source-delta manifests. Archived snapshot Markdown is validated by exact file
  inventory and byte/hash identity rather than resolving historical relative
  links against the current tree. The declared historical duplicate
  `runtimeValidationExecuted` in `docs/acc01-iam-p01-h05-source-delta.json` is
  accepted only because its occurrences carry the same value and the file hash
  is pinned; undeclared or conflicting duplicates remain rejected.
- Updated `scripts/validate_foundation.py` and `scripts/validate_hardening.py`
  with archive-aware validation and regression tests in
  `tests/contract/test_foundation_validator.py`.
- Added the controlled IAM P01 schema inventory entry, standardized schema `$id`,
  and three positive mapped examples:
  `examples/platform/IamP01Command.json`,
  `examples/platform/IamP01Receipt.json`, and
  `examples/platform/IamP01Page.json`; updated `examples/schema-map.json`,
  `schemas/inventory.json`, and `docs/06-contracts/schema-inventory.md`.
- Completed `packages/contracts/openapi/controlled-iam.yaml`: every operation now
  documents summary, description, security, tenant scope, authorization, Audit
  and validation metadata, with validated success-response examples.
- Extended `tests/identity/test_iam_p01_contracts.py` for inventory/example
  completeness and OpenAPI metadata/example validation.

Final Foundation command:

```powershell
.\.venv-validation\Scripts\python.exe .\scripts\validate_foundation.py --require-jsonschema --require-openapi
```

Result: exit 0, `passed: true`, `errors: 0`, `warnings: 0`. Evidence:
`docs/hardening-validation-results.json`
SHA-256 `072c1d2c3fbdebe653f09de5c4a7464ceaba07bbd27ae8d599ff080b22693cff`.
The archive contract verified 10 snapshots, 79 snapshot files and 14 historical
manifests; Foundation validated 27 schemas, 94 positive examples, 637 negative
structural mutations, 66 OpenAPI operations and 374 OpenAPI examples.

The Foundation validator regression suite passed:

```powershell
.\.venv-validation\Scripts\python.exe -m unittest tests.contract.test_foundation_validator -v
```

Result: 12 tests, OK. The IAM contract suite passed 6 tests via the Contracts
source gate.

## 2. Engineering-only validation path and defects resolved

The official Owner workflow was not weakened. Separate engineering-only entry
points operate under an engineering protected root and never use
`C:\OwnerProtected`:

- `scripts/iam-p01-engineering-browser-validation.ps1` for targeted Browser runs.
- `scripts/iam-p01-engineering-full-validation.ps1` for fresh and upgrade full
  cycles, including source gates, synthetic approvals derived from each fresh
  target's own audit review, runtime stages, Seal and seal verification.
- `scripts/iam_p01_engineering_seal_verify.py` for hash verification and
  isolated-copy tamper detection.

Defect register:

| ID | Finding | Resolution |
|---|---|---|
| FND-001 | 273 broken links inside byte-preserved historical snapshots and one historical duplicate JSON property | Added explicit archive integrity contract with pinned file inventories/hashes and strict duplicate semantics; historical bytes unchanged |
| FND-002 | IAM schema missing inventory entry and positive mapped example coverage | Added inventory entry, schema `$id` consistency, three examples, schema map and regression tests |
| FND-003 | Controlled IAM OpenAPI missing metadata, security/validation/tenant declarations and response examples | Completed all eight operations and added contract tests |
| ENG-001 | Manifest needed contract-remediation sources tracked without altering historical manifests | Moved the two active contracts and contract test to changed rows; updated hashes/ownership pin in manifest; current candidate is `2d2604...` |
| ENG-002 | Initial targeted Browser attempt timed out on the create-user receipt journey (preserved, not reused) | Added bounded safe `interactionState` diagnostics (mutation request status and mapped UI alert kind) and preserved failed target; fresh targeted and full Browser runs passed with HTTP 201 and all eight journeys |
| ENG-003 | Full-cycle engineering driver initially misread a stage return value after Prepare | Fixed engineering driver only; failed target preserved; fresh full cycle passed |
| ENG-004 | Seal failed on Windows hashing the runtime-open `runtime-process.log` | Seal now reads with shared-read access while preserving recorded byte size/hash; fresh and both upgrade cycles sealed and verified; tamper test rejected modified copy |

Preserved failed engineering targets (not accessed, reused, modified, cleaned or
sealed; listed for transparency):

- `IAM-P01-ENG-BROWSER-a88ffa1121d9486d80564fea442689e1/nexus-val-3320ad64bdf9403c91bea155529d674b`
  (candidate `aa6b2dd...`, failed Browser receipt journey; evidence preserved).
- `IAM-P01-ENG-Fresh-34d110b5665b4976a1ab06b79eab331a/nexus-val-7233c5f5d374431eb213ab66be048160`
  (early engineering driver failure after Prepare; preserved).
- `IAM-P01-ENG-Fresh-7b92395ce6f5461f97237f26e08b816d/nexus-val-06a0e5cddc6647cab3d94becb88659d7`
  (candidate `aa6b2dd...`, Seal Windows open-log hash failure; all prior stages
  passed; preserved).

Historical preserved targets, including H08/017
`nexus-val-49398973d03144cf97312d6dd53da0a3` and H08/016
`nexus-val-945ffd4aec9e417393d6092456e339f5`, were never inspected or reused.
All historical snapshot and manifest bytes remain unchanged; migration hashes
`acc01_001` through `acc01_007` and `acc01_008`
(`75dc104f0e7c790b16962affc503b55958f7b51c133e26b182868a3d3a7e400f`) were
re-verified unchanged.

## 3. Live full-cycle validation results

All three cycles ran against fresh, independent task-owned PostgreSQL containers
and fresh isolated target directories under the engineering protected root.
The Fresh cycle ran all nine source gates on the final candidate:
SourceIntegrity, Preservation, Application, Boundaries, Contracts, MemoryHTTP,
Domain, Console (frontend typecheck/test/build) and AuthorizationContracts. All
passed. Upgrade cycles revalidated CandidateSourceIntegrity and ran the complete
target lifecycle from the upgraded database. All targets and evidence remain
preserved; no automatic cleanup or retry occurred.

| Mode | Run ID | Full report SHA-256 | Sealed evidence SHA-256 | Seal verification SHA-256 |
|---|---|---|---|---|
| Fresh | `nexus-val-7746412db67045e281d8c53669c2b946` | `09e1969a2c239708fe201a36645b915475f285847c4c817944c528be18808fbd` | `e984189d91d97629e2cfc229604599797c5da145fe9458bac66e65f3e998a74c` | `2151e5104fb9a17457adb1e79e5d8e8196129356b37104c0d79b45f0419fe62b` |
| Upgrade from `acc01_006` | `nexus-val-1e23f9ac52394fbcb8c6f6f29018da22` | `eac6ceca23c38ce39604c3f606aae11df8ef0456c8609851eefaafd3373dc32a` | `5d09d1aacbdcd3f5b3d276617af52814b01dec09bc84444625ddb12136954bf4` | `59d41ddc9bcfdda1aa6980a960b33ed8c0cc5205ebec1d9a60b330ac89d0f7f1` |
| Upgrade from `acc01_007` | `nexus-val-66f2f4f23fd9409ab7123f6240ba090f` | `d2ef6d9bb749488d480abf4e88de0af4c868f72d9712648627ceff3da1d1ed61` | `3b33322499430f9828b6bd7f7bd9cbfbb315a82aeace47963cf715f2543979b5` | `b8f4b2ef543a7129152778a3c6a43c2b69f98131f07602afc2ea134bc900bf62` |

Reports are under `%LOCALAPPDATA%\Temp\opencode\iam-p01-eng-full-<Mode>-<guid>\`.
For each cycle:

- Fresh install/upgrade, AuthorizationCatalog, SQLRegression, AuditReview and
  full PostgreSQL behavioral/security suite passed. PostgreSQL evidence records
  `preservationVerified: true`, `capabilityEnvelopeVerified: true`, negative
  receipt-select/unauthenticated denials, and application scenarios covering
  membership, tenant isolation, concurrent mutations, last-administrator
  protection, Audit chain/outbox, lifecycle, receipts, constraints and fences.
- DurableHTTP passed its durable create/update/lifecycle/reconciliation,
  cross-tenant directory denial and asserted-identity-header denial checks.
- Restart/RestartValidation passed with a real PID change and persisted state:
  Fresh `39812 -> 32672`, Upgrade006 `43220 -> 18832`, Upgrade007 `48328 -> 22180`;
  each recorded canonical Audit continuity (`26 -> 43` events) and revoked
  session denial before and after restart.
- Full Browser passed all eight journeys on all three cycles: login,
  users-heading, seven-sections, directory state or honest denial,
  create-user-dialog-receipt, reload-stable-initialization,
  six-groups/twenty-three-entries and no-credential-marker-in-dom. The Fresh
  Browser evidence is `browser-journeys.json` SHA-256
  `5b0bdb4740176a73de8c5612f6d720e650a29bdda8f97fd7645fbbfe9876000b`.
- Evidence Seal passed on all three targets. Engineering seal verification
  verified the sealed manifest (Fresh: 19 files) and rejected a byte-tampered
  isolated copy with `seal.hash-mismatch:external:Browser:browser-journeys.json`
  while the preserved originals remained unchanged.

Frontend source-gate evidence (Fresh Console stage, report SHA-256
`7decfc4665fd989edbc230eadc4d3a53f38d0226e5205c757c706f203056e173`)
records successful `frontend-typecheck`, `frontend-test` and `frontend-build`.

## 4. Reproducible commands

```powershell
# Foundation
.\.venv-validation\Scripts\python.exe .\scripts\validate_foundation.py --require-jsonschema --require-openapi
.\.venv-validation\Scripts\python.exe -m unittest tests.contract.test_foundation_validator -v

# Targeted engineering Browser path (fresh parent/evidence generated under engineering root)
pwsh -NoProfile -File .\scripts\iam-p01-engineering-browser-validation.ps1 -OwnerRun

# Full engineering cycles on independent fresh targets
pwsh -NoProfile -File .\scripts\iam-p01-engineering-full-validation.ps1 -OwnerRun -Mode Fresh
pwsh -NoProfile -File .\scripts\iam-p01-engineering-full-validation.ps1 -OwnerRun -Mode Upgrade006 -SkipSourceGates
pwsh -NoProfile -File .\scripts\iam-p01-engineering-full-validation.ps1 -OwnerRun -Mode Upgrade007 -SkipSourceGates
```

No Git commit, stage or push was performed. No Production activation, Owner
acceptance, Gate A change or cleanup of preserved targets is claimed.
