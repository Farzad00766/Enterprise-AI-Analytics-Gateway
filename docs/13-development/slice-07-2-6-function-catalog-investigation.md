# Slice 07.2.6 function catalog discrepancy: offline proof

## Confirmed finding

The frozen diagnostic `docs/slice-07-2-6-target-diagnostic-owner01.json`
has SHA-256 `a36664b41beb457dec39c2400ad02a2f9a6db4608bb91f866cbe0648266f647c`.
Its functions-section hashes can be reproduced exactly by changing only the
order of two ACL entries for `organization.valid_identifier(value text)`.

| Projection | SHA-256 |
|---|---|
| Historical expected | `090126ab8d50435c8f8973226229e612624b7d42fb966a847cdceb9813cad2d2` |
| Historical expected with that one ACL-entry transposition | `b189d368a0a730905d6e4bbe68ff36f4a0a1aca9678076ad0497ec6c4f8270a8` |

Expected suffix:

```text
eaag_s041_coordination=X/eaag_s02_migrator,eaag_s041_identity_cap=X/eaag_s02_migrator
```

Reconstructed actual suffix:

```text
eaag_s041_identity_cap=X/eaag_s02_migrator,eaag_s041_coordination=X/eaag_s02_migrator
```

All remaining entries and all other projected function fields are unchanged
in the hash-matching reconstruction. There are no missing or unexpected function
identities in that reconstruction. The changed field is `proacl::text` only.
The multiset of ACL entries is equal, including grantees, EXECUTE privileges,
grant-option notation and grantors. This establishes an ACL-order difference,
not an added or missing direct privilege, for the frozen projection mismatch.
It does not certify the full target or authorize acceptance.

## Exact source path

`scripts/audit_lease_validation.py:200–203` projects eight fields:
schema, function name, identity arguments, result type, owner, SECURITY DEFINER,
configuration (`proconfig`) and ACL text. Rows are ordered by schema/name/identity
arguments. Function definitions are hashed separately at lines 210–218; bodies
are not part of this functions-section projection.

`scripts/slice072_catalog.py:41–42` selects the expected security projection
from `docs/slice-06-4-user-live-ver03.json`, under `after.security`.
At lines 58–66, `verify_delta()` removes the writer's additional EXECUTE ACL entry
from `audit.integrity_lock` and removes the four reviewed Attribution functions:
`workspace_owned`, `integrity_status`, `append_event_v2`, `protected_append_v2`.
It does not reorder other ACLs. The complete normalized projection comparison
at lines 106–107 consequently fails on the changed ACL order.

The provisioning-sequence difference explains that order:

- `s041_001_coordination.sql:5` grants the governance capability EXECUTE.
- `s041_003_identifier_check_privilege.py:16–20` grants the Identity capability
  EXECUTE.
- `scripts/run_slice0726_target.py:196–200` completes migration through
  `s041_003` **before** running the `041` support SQL.
- `infrastructure/database/testing/s0726_support_041.sql:3` then grants the
  coordination login EXECUTE.

Thus fresh provisioning applies the Identity grant before the coordination
grant. The accepted historical projection records the opposite ACL-entry order.
The verifier compares raw ACL text and therefore distinguishes these sequences.

## Scope and next action

No further live diagnostic is necessary to identify this frozen mismatch.
The exact two hashes are verified before drawing the conclusion. The focused
proof also checks that Candidate04 package files remain byte-identical.

The earlier verification stopped before the separate function-definition and
downstream capability/capture checks. Their live outcomes remain unknown.
No inference of complete security equivalence or final target acceptance follows.

Architecture review must decide a separately scoped response to provisioning-order
sensitivity. This investigation changes neither provisioning nor comparison
normalization and recommends no target rebuild, grants, revokes or migration rerun.

Reproduce the proof without database access:

```powershell
.\.venv-validation\Scripts\python.exe -B -m unittest discover `
  -s tests/secrets -p test_slice0726_function_catalog_proof.py -v
```

Stage 09 recovery and Stage 10 remain unauthorized. Gate A remains Blocked;
Production Runtime remains Disabled. Stop for architecture review.
