# Phase 01 Slice 07.2.2 validation readiness

This slice updates the PostgreSQL validation harness for the unapplied `s072_001`
candidate. The accepted fixture revision remains `s064_001`. All work for this
assignment used offline source inspection and execution.

| Finding | Source reproduction and correction | Offline regression |
|---|---|---|
| VAL-R0721-01 | The inherited stage environment caused four Slice 07.1 cases to be skipped. `fixture_environment`, `discover_fixture_tests` and `execute_tests` in [run_slice072_handoff.py](../../scripts/run_slice072_handoff.py) set the exact flags before import, check exact IDs and discovered skips, restore the caller's environment, and confine the private namespace allocation to the two authorized rebuild stages. The Audit/Policy selector now also loads the seven existing architecture policy-boundary tests required by its reviewed ID filter. | Fresh processes exercise actual discovery and stage routing with controlled test and allocator substitutes. Offline discovery removes inherited PostgreSQL flags and fixture consent. |
| VAL-R0721-02 | The barrier flag sent the exact grants test through the historical verifier at either revision. [test_audit_postgresql.py](../../tests/integration/audit/test_audit_postgresql.py#L546) preserves its test identifier and invokes `verify_profile_security` in [slice072_catalog.py](../../scripts/slice072_catalog.py#L229) from a read-only transaction. The verifier checks actual revision against the approved profile. `s064_001` uses the existing historical assertions. `s072_001` verifies the exact additive delta, ownership, direct EXECUTE grantors and grantees, denied direct table and column access, absence of runtime owner membership, PUBLIC restrictions, and Workspace RLS. | Controlled revision selection, direct column access rejection, and unexpected catalog delta rejection. |
| VAL-R0721-03 | The predecessor of the next stage previously had no independently captured fixture after-state. `fixture_stage`, `observe_fixture_after` and `preservation` in [run_slice072_handoff.py](../../scripts/run_slice072_handoff.py) verify the accepted baseline and immediate predecessor, capture both observations, compare catalog and sequence state, and preserve the applicable hash multisets. A failure keeps available test evidence and attempts one read-only observation after a started run. | Controlled successful, failed, unavailable, and drifted observations. The tests reject changes to an earlier v1alpha2 actor record even if its old-column hash still matches. |
| Constraint definitions | `verify_attribution_security` checks the actual catalog CHECK definitions against the reviewed SQL via [slice072_constraints.py](../../scripts/slice072_constraints.py). It also checks the exact set and validity, type, and inheritance flags. Normalization is restricted to the reviewed expression grammar and equivalent PostgreSQL deparse forms. | Equivalent syntax passes. Weakened predicates and unexpected metadata fail. |

## Fixture opt-ins

The suffixes below use the exact form `EAAG_SLICE<suffix>_RUN_POSTGRESQL=1`.
All five fixture stages also set `EAAG_AUDIT_FIXTURES_AUTHORIZED=1` for their
own discovery and execution. Only PostgreSQL and combined stages allocate
`EAAG_SLICE02_RUN_ID`. Review, read-only, migration and offline stages enable
no PostgreSQL tests.

| Stage | Suffixes |
|---|---|
| Attribution | 072 |
| Secret | 072 |
| Audit/Policy | 0521, 06, 063, 064, 064_BARRIER, 072 |
| PostgreSQL | 02, 03, 04, 041, 051, 0521, 06, 063, 064, 064_BARRIER, 071, 072 |
| Combined | 02, 03, 04, 041, 051, 0521, 06, 063, 064, 064_BARRIER, 071, 072 |

## Evidence and limits

The [pre-change inventory](../slice-07-2-2-prechange.json) binds the 138
immediate working-tree paths, 248 protected historical bindings, 21 applied
migrations, both candidate migration files, and the 920 exact existing test
identifiers. The earlier review manifest and inventory were verified locally.
The separately cited 159-file source archive was unavailable for independent
hashing in this workspace.

The [offline run](../slice-07-2-2-offline-candidate02.json) records 717 passing
tests, including 11 new offline cases, with zero failures, errors or skips.
All 920 immediate identifiers are preserved. The final set has 931 unique
identifiers, including 214 PostgreSQL cases discovered and left unexecuted.
The initial offline attempt remains available with its fixture-discovery test
failures.

The `slice-07-2-2-quality-candidate02.json` and
`slice-07-2-2-foundation-candidate02.json` reports record their commands and
results. The `slice-07-2-2-validation-inventory.json` and
`slice-07-2-2-source-review-manifest.json` files bind the evidence, changed
source fingerprints and complete working-tree inventory.

## Remaining live validation

The [owner-operated handoff](slice-07-2-2-postgresql-handoff.md) preserves
16 individually authorized stages for use after independent source review.
Its observations bound the states at the two observation points. A failed
stage with a captured after-state still cannot authorize a successor. The
exact `s072_001` security projection, PostgreSQL expression deparsing, fixture
behavior, migration outcome and ledger no-ops require live validation.

P1-011 and P1-012 remain Partial. VAL-013 and VAL-017 remain Open.
INT-R03 remains unresolved for production. Gate A remains Blocked and
Production Runtime remains Disabled.
