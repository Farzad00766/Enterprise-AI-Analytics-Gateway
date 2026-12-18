# FP005-S06-H04-R05 bounded protected quality closure

## Current acceptance overlay

**FP005-S06-H04-R05_OWNER_VALIDATION_ACCEPTED**.
The Owner's explicit bounded S06/H04 acceptance and actual evidence bindings are
recorded in [the acceptance register](fp-005-s06-h04-owner-engineering-acceptance.md).
Validated candidate `15bbf0f0cc680dfd32ca4c82cac998d7a5c3ae822e0d52e845c94b0de490e57f`
is immutable. Five historical B017 debts remain open; raw Ruff is not clean.
Publication PENDING_OWNER_PUBLICATION; Gate A BLOCKED; Production DISABLED;
S07/S08/FP006 NOT_STARTED. The source-preparation account below is historical,
not the current validation/acceptance status.

## Historical source-preparation checkpoint

Status: **FP005-S06-H04-R05_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Owner authorizations R05-OWNER-AUTH-001/002 implemented in source only.
Gate A BLOCKED; Production DISABLED; S07/S08/FP006 NOT_STARTED;
Engineering Acceptance NOT_GRANTED. `FULL_SECURITY_A_C_REQUIRED`.

## Provenance and exact protected change

Previous candidate:
`816a8fa13da63452bd7551ca3655a43b1c29522fc92a79876ebebfae4ce732d8`,
preserved byte-for-byte in `docs/fp005-s06-h04-r05-starting-candidate.json`.
R03/R04 Owner evidence and failed Stage C records remain unchanged.

Applied precisely the R04 proposal
`docs/proposals/fp005-h04-r04-protected-formatting.patch.txt` to
`tests/fp004/test_persistence_contract.py`; proposal retained as historical review
record, not rewritten. Before:
`b7909f457d7efdabc52cb4af0a0fa793c4dfa32d364d4ba854712c3257e0cabd`.
After:
`5a070c72a807b111a5684e08c8fee02d97761ab70aa33138bf78f4f11dd908b3`.
The proposal's removed/added lines are the exact R05-only diff; the broader
Git HEAD diff additionally contains historical S06-AD-059 adaptation and must
not be mistaken for R05 scope.

- Five import blocks reordered, same branch/module/symbol dependencies;
  no import is added/removed. Configuration/target modules define constants,
  classes and functions without connections on import; final harness imports
  reviewed bootstrap/profile/adapter modules, not protected operations.
  Moving inert owning imports ahead of harness imports does not change callable
  binding, profile selection or credential acquisition. No product import altered.
- Six long expressions wrapped only; literal values, order of evaluation,
  short-circuit conditions and assertion messages are unchanged.
- Five broad historical exception assertions and all other assertions remain
  unchanged. Ten inherited + nine specific tests, skip opt-in, inheritance,
  runtime behavior and fixture ownership preserved.

## Disposition of original 29 findings

| Original findings | Count | R05 disposition |
|---|---:|---|
| R04 unprotected F401/UP038/F841/B033/I001 | 13 | R04 fixes preserved, including callable compatibility export, page semantics, check_admin call and set membership |
| Protected I001 | 5 | Authorized import ordering applied |
| Protected E501 | 6 | Authorized wrapping applied |
| Protected B017 | 5 | Original assertions retained; exact historical debt ledger and gate verifier implemented; acceptance awaits Owner Ruff execution |

These are source dispositions, not executed Ruff PASS results. Expected raw
Ruff result remains **five B017 findings**, never zero raw violations.

## Historical exception mechanism (R05-OWNER-AUTH-002)

`docs/fp005-historical-b017-ledger.json` registers debt R05-B017-01..05.
Each binds B017, exact source/class/method and canonical assertion-source AST
(including body/context, excluding shifting line numbers), historical Git blob,
before/after source hash, Ruff configuration hash and Ruff 0.12.0.
The candidate manifest directly binds both ledger and protected file, thereby
binding exceptions to the specific candidate without recursive self-hashing.

`scripts/fp005_historical_lint.py` runs **only during Owner Stage C**:

1. Verify complete candidate integrity before invoking the pinned interpreter.
2. Execute unfiltered `ruff check --output-format json` over all candidate Python
   files, including protected FP004. No fix, ignore, noqa or file exclusion.
3. Preserve exact stdout/stderr bytes, native exit and hashes in a unique
   `ruff-raw-<uuid>` evidence directory; preserve actual Ruff version output.
4. Require actual native Ruff exit 1, empty stderr, exact version/config,
   candidate-bound source and ledger hashes, exactly five raw findings.
5. Match every finding to the reviewed B017 assertion's exact method/AST and
   actual line span; require a bijection. Missing/extra/duplicate/stale findings,
   changed rule/file/AST/hash or changed candidate fail closed. Even raw zero
   findings fail the expected-five contract rather than silently accepting
   stale debt. Any exception in verification leaves raw evidence and gate exit 1.
6. Emit `RUFF_PASSED_WITH_FIVE_AUTHORIZED_HISTORICAL_EXCEPTIONS` only after
   verification; record rawViolationCount=5, acceptedHistoricalExceptions=5,
   rawRuffClean=false. This is a qualified quality gate, not a clean raw run.

Stage C now invokes this gate before Architecture/Foundation/pip/graph/integrity.
Successful functional/child evidence is not reused. No resume policy change,
stage skipping, snapshot shortcut or candidate-integrity bypass is introduced.
The independent FP004 19-test execution remains required; ordinary offline skips
remain SKIP, never PASS. Raw failure history is not relabeled as accepted debt.

## Changed files and regression preparation

- Protected formatting: `tests/fp004/test_persistence_contract.py`.
- Gate implementation: `scripts/fp005_historical_lint.py` (new).
- Full Owner Stage A/C wiring: `scripts/fp005_owner_validation.py`.
- Debt ledger: `docs/fp005-historical-b017-ledger.json` (new).
- R04 preservation test: `tests/fp005/test_fp005_h04_r04_static_quality.py`
  now checks the explicit authorized before/after ledger rather than freezing
  the preauthorization hash forever.
- New verifier positive/negative controls:
  `tests/fp005/test_fp005_historical_lint.py`; exact five, missing/extra/rule/
  path/line/hash/AST mismatch. These and R04 semantic controls are included in
  focused Stage A. Tests do not invoke Ruff/DB.
- This report, handoff/open-issues, starting snapshot and manifest/detached hash.

All tests authored, NOT_EXECUTED. No Python/Ruff/tests/validators/Foundation/
Docker/SQL/migrations/install/builds ran in preparation; no staging/commit/push.
No new product entry point, migration or dependency; no Audit/chain/digest/
authorization/RLS/privilege/capacity semantics change. Applied fp005_007/008
SQL/wrapper hashes, all exclusions and all other protected bindings stay unchanged.
The FP004 row also exists in protectedPreservationBindings; its current hash is
explicitly advanced under R05-OWNER-AUTH-001 with its prior hash/Git blob retained
in the row. The protected set is not reduced or bypassed. The inherited manifest
counter `protectedUnchanged` denotes preservation-bound rows (1891), not a claim
that the specifically authorized FP004 bytes did not change; the increment
separately records exactly one authorized protected-binding update.
The previously authorized direct binding for FP004 is updated with explicit R05
before/current provenance; the historical baseline is not silently replaced.

## Owner commands

Preflight:

```powershell
& 'E:\Enterprise AI Gateway\scripts\fp005_h04_owner_validation.ps1' -Phase CandidatePreflight
if ($LASTEXITCODE -ne 0) { throw 'Stop and preserve prerequisite evidence.' }
```

Full validation, only after preflight exit 0:

```powershell
& 'E:\Enterprise AI Gateway\scripts\fp005_h04_r03_validation.ps1'
if ($LASTEXITCODE -ne 0) { throw 'Stop; return stage evidence and raw Ruff directory.' }
```

Existing consolidated script executes candidate/bootstrap, read-only Audit
reconciliation, SECURITY → A → C. C runs offline/live regression, actual raw
Ruff + exception verification, Architecture, Foundation with required JSON
Schema/OpenAPI, dependency consistency, migration graph and candidate integrity.
No retained migration advance/reapplication/reset/reconstruction.
Independent final FP005/FP004/capacity evidence and Owner acceptance remain
mandatory separate obligations. Source closure removes the prior authorization
blockers; actual quality-gate behavior and all execution outcomes remain pending.
