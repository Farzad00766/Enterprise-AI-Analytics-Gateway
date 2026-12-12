# Slice 07.2.7 — Candidate01 contracts

Status: offline candidate pending independent review. This implements the approved
VAL-R10-01–09 direction, not historical discrepancy consent or live authorization.
Audit/Identity/Policy product behavior and the Candidate05 ACL contract are unchanged.

## Synthetic Policy session prerequisite

`tests/integration/policy/policy_session_fixture.py` is test-host code only.
It accepts a test instance, not arbitrary principal IDs or tokens. Before writes it
requires the isolated `policy_execution` context, explicit fixture consent, an exact
approved Policy test ID and identity/context/coordination/platform engines bound to
that target. Existing engine listeners verify target markers and restricted roles.
No administrator or migrator performs session insertion.

Fresh UUID-based principals, credentials, scopes and memberships are committed through
the existing fixture and restricted adapters. The helper verifies an active matching
principal and current unrevoked credential, derives time from the database, and commits
a typed Session with a fresh opaque-token digest and session identifier. Existing
issuer/audience, expiry and credential-version constraints remain in force.

This is synthetic session seeding, not proof of password authentication. No login,
throttle reservation, successful authentication audit event, cleanup, restoration or
rewrite of retained records is performed. Shared Context authentication setup is
unchanged. Actual PostgreSQL session/credential/principal lookup, Context resolution,
Policy evaluation, enforcement and committed membership-revocation revalidation remain.

Dedicated Identity integration tests retain real login, global/account/origin throttle,
audit-outage, revocation, expiry and opaque-token coverage. These are still in the exact
214-ID PostgreSQL population. No test ID is removed or renamed.

## Preservation and repeatability

The shared isolated-target execution primitive requires exact equality of the complete
`identity.throttles` commitment multiset, in addition to strict historical subset,
sequence and V2 preservation. No throttle exception exists. The canonical exception
remains solely the separately authorized five-row `s04_test.audit_intents` fixture rebuild.

The same Policy class/helper is selected by full Stage 10, the separately authorized
two-case repeat, and Combined. A recovery attempt runs all 214 PostgreSQL IDs (212/2).
The repeat runs only the exact two Policy IDs on the same retained isolated target;
it must preserve the canonical endpoint exactly and every prior isolated row. Its
separate results cannot be represented as another full 214-case execution.
Stage 10 acceptance requires both successful executions and independently verified
after-captures. Offline substitutes are not evidence of live repeatability.

## Frozen historical boundary

The original Stage 10 report remains failed:

`docs/slice-07-2-2-live-v726-pg05.json`

SHA-256 `da66431d43c423b8de3fbcedf7c92e69ebd632092194cdac0d43dceb8f36bb2e`.

The old source digest, Stage 09 acceptance and complete historical chain are independently
validated against their own bindings, not current sources. The Candidate05 archive is pinned
at `e49379a4ed5b1c3157b7b32c03ed716b2705726b62c6d9c70f2db39b5c8bac13`.
The original successful 212/2 component outcomes, exact before/after captures, unchanged
catalogs/revisions, canonical five-row exception, all other isolated row containment and
V2/sequence preservation are revalidated offline.

The historical discrepancy is independently derived as:

- Missing once: `511eae529f2a899f861f385077ecf3c4f44dc68b572bcba5d24860bbddccfcea`.
- Added once each:
  `13754233626a12eca9b96093cf39a848baac16a767e6fe24061324abc21886c3`,
  `6aa31f5aab1c06d3c1e9a2af1ff7c84354db25e0602cec5a006d5db541fe0adc`,
  `e4505ec4ba3a1a15058100e720bd39118557030bf626a80e8262b4da686fde80`.
- Canonical endpoint digest:
  `ecf6eefcd8978e6d01790af7ff95af9bf60275dbe935003b0f8bacce035cbdb4`.
- Isolated endpoint digest:
  `c50535e291292760bb2840c89856b404ac4e0463957e27482aac7a6b5f363a33`.

The missing commitment's attribution remains unresolved. It is not identified as the
global throttle row. A distinct immutable owner disposition requires explicit
`--accept-unresolved-attribution` and Architecture Owner consent. It accepts only this
exact historical discrepancy and endpoints for recovery, never marks original
preservation as passed and grants no future waiver.

## Recovery protocol

`run_slice0727_recovery.py` uses existing publication, source verification, target capture,
exact-population and preservation primitives. Its distinct records are:

1. `review`: current source digest and successful offline reports; frozen history.
2. `assess`: bound review; exact read-only equality with both retained after-captures.
3. `dispose`: bound assessment/review; explicit unresolved-attribution acceptance.
4. `approve`: bound disposition chain; exact fresh full-attempt and repeat tags.
5. `attempt`: single-use checkpoint consumed before execution; all 214 cases.
6. `repeat`: separately authorized exact two-case execution, bound to successful first
   attempt and the same checkpoint; another exclusive consumption receipt before execution.
7. `result-review`: both successful proofs, both target captures and complete lineage.
8. `accept`: explicit owner decision and fresh exact verification of both latest endpoints.

One disposition cannot be consumed by multiple checkpoints. Failures/interruption retain
consumption markers and cannot authorize repeat/acceptance or automatic retries. An
unsuccessful execution that changes the retained endpoint requires a new owner decision,
not reuse of these frozen endpoints.

The Stage 10 acceptance remains `stage11Authorized=false`. Combined requires separate
authorization and the explicit `--postgresql-acceptance` link. Normal successful Stage 10
predecessors remain supported. Recursive validation through Stages 12–16 reaches the
disposition, checkpoint, full execution, repeat and acceptance. The historical boundary
is explicit; all subsequent isolated preservation is strict.

No live operation, owner discrepancy disposition or production acceptance is included.
P1-011/P1-012 Partial; VAL-013/017 Open; INT-R03 Unresolved; Gate A Blocked;
Production Runtime Disabled.
