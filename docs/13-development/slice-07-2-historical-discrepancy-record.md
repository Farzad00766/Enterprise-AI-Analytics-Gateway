# Slice 07.2 historical isolated-target discrepancy

[Original Stage 10](../slice-07-2-2-live-v726-pg05.json) ran all 214
PostgreSQL cases successfully and failed isolated-target preservation. The
exact difference in the `identity.throttles` commitment multiset was:

| Difference | Multiplicity | SHA-256 commitment |
|---|---:|---|
| Missing | 1 | `511eae529f2a899f861f385077ecf3c4f44dc68b572bcba5d24860bbddccfcea` |
| Added | 1 | `13754233626a12eca9b96093cf39a848baac16a767e6fe24061324abc21886c3` |
| Added | 1 | `6aa31f5aab1c06d3c1e9a2af1ff7c84354db25e0602cec5a006d5db541fe0adc` |
| Added | 1 | `e4505ec4ba3a1a15058100e720bd39118557030bf626a80e8262b4da686fde80` |

The exact historical row identity remains unresolved. The
[owner disposition](../slice-07-2-7-dispose-v727-dispose02.json) accepts this
exact discrepancy for recovery from the retained canonical and isolated
endpoints only. The original result remains failed. The evidence supports
preservation at the accepted observation points. It gives no reconstruction
of the historical row, continuous preservation claim, permanent exception, or
authority to change historical commitments.

The [Synthetic Session Fixture contract](slice-07-2-7-contract.md) seeds a
test-only session on the isolated target using restricted adapters. It leaves
production authentication and throttling unchanged. The real resolver,
committed revocation and Policy revalidation still run in the test. The
[full recovery](../slice-07-2-7-attempt-v727-attempt02.json),
[Policy repeat](../slice-07-2-7-repeat-v727-repeat02.json) and
[Combined run](../slice-07-2-2-live-v727-all02.json) each preserve the retained
throttle commitment multiset exactly. Canonical and isolated row evidence
remain separate.
