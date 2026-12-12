# Slice 07.2.3 Attribution diagnostics and recovery readiness

This is the offline implementation candidate based on the accepted
[investigation report](phase-01-slice-07-2-3-attribution-investigation.md).
The original race error remains unclassified at the database and statement
level. The applied fixture revision remains `s072_001`. The last accepted stage
is `v722-noop` and the original `v722-attr` evidence remains failed.

## Changed implementation and justification

| File | Reason |
|---|---|
| [slice0723_race.py](../../scripts/slice0723_race.py) | Bounded allowlisted diagnostics, explicit worker context, primary error preservation and exact read-only lock observation. |
| [test_secret_attribution_postgresql.py](../../tests/integration/secrets/test_secret_attribution_postgresql.py) | Instrument the existing race identifier and require an exact blocking edge while retaining its predicate, schedule and three security assertions. |
| [slice051_diagnostics.py](../../scripts/slice051_diagnostics.py) | Reuse existing exception and phase classification with narrow repository frame additions and an existing Audit capacity SQLSTATE. |
| [run_slice0721_offline.py](../../scripts/run_slice0721_offline.py) | Capture sanitized case errors when the recovery runner explicitly activates Attribution diagnostics. |
| [run_slice072_handoff.py](../../scripts/run_slice072_handoff.py) | Reuse exact-ID fixture verification and after-capture through an optional test executor. Preserve normal stage and predecessor rules. |
| [run_slice0723_recovery.py](../../scripts/run_slice0723_recovery.py) | Independent assessment, owner checkpoint approval and a single-use Stage 07 attempt under a separate evidence namespace. |
| [run_slice0723_offline.py](../../scripts/run_slice0723_offline.py) | Freeze immediate inputs and generate fresh offline, quality, and Foundation evidence. |
| [test_slice0723_recovery.py](../../tests/secrets/test_slice0723_recovery.py) | Controlled diagnostic, authorization, retention and checkpoint regression cases without PostgreSQL interaction. |
| [validate_foundation.py](../../scripts/validate_foundation.py) | Check numeric Markdown line references against the target's actual line count. This preserves the reviewed investigation's line reference verbatim while still rejecting missing headings, malformed line references and out-of-bounds references. |
| [pyproject.toml](../../pyproject.toml) | Include the diagnostic module and Foundation link validator in the quality reconciliation. Baseline formatting and lint debt are recorded rather than reformatted. |

The [diagnostic schema](../slice-07-2-3-race-diagnostics.schema.json) fixes the
published fields and allowlists. The [contract](slice-07-2-3-diagnostics-and-recovery-contract.md)
defines assessment, approval and attempt bindings. The
[owner handoff](slice-07-2-3-recovery-handoff.md) supplies separately authorized
operations and stop conditions. It contains no automatically advancing script.

## Offline evidence

The [initial inventory](../slice-07-2-3-prechange.json) pins the immediate
worktree, original 61 source bindings, seven-stage evidence chain, exact
test populations and applied candidate migration fingerprints. Final validation
records use the `candidate04` tag. The validation inventory records exact IDs,
outcomes, source fingerprints, historical binding checks and prior attempts.
The source review manifest binds the independently reviewable ZIP contents.

The original failed SHA-256 is
`4da03f916bd6fccc5b532cb7551d84def7fb44edfee3dee3ff52b279293265d2`.
The original Ledger No-op SHA-256 is
`835537be8c01dca8e891af45269d1ec6ed0de533c2819ef20d19a841c7de96e4`.
The prior investigation and all original evidence retain their exact bytes.
All 248 protected bindings, 21 previously applied migration files, and both
now-applied `s072_001` files were checked against their approved fingerprints.

## Live requirements and disposition

Independent source review must verify bounded observer visibility and SQL
behavior under the existing migrator role before any live acceptance. Any
future Stage 07 attempt requires assessment, exact current-state equality,
one explicit checkpoint and separate fixture consent. The fixture's original
race, candidate absence and isolation assertions still determine the result.
No live recovery assessment, diagnostic run, fixture mutation, PostgreSQL
test, migration, production activation or Stage 08 action was performed.

P1-011 and P1-012 remain Partial. VAL-013 and VAL-017 remain Open.
INT-R03 remains unresolved for production. Gate A remains Blocked and
Production Runtime remains Disabled.
