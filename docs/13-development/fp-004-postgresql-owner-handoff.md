# FP-004 PostgreSQL Owner handoff — blocked preparation

This original blocked plan is superseded by the maintained executable
`scripts/fp004-postgresql-owner-validation.ps1` and
[actual target/execution/startup instructions](fp-004-postgresql-executed.md).

**NOT EXECUTABLE FOR DATABASE VALIDATION.** Source/security conflicts are in the
[D01 assessment](fp-004-dual-profile-assessment.md). No parity or protected PASS.
Codex must not execute protected stages. No historical Slice scripts/tests.

## Proposed isolated identity (not created)

- Database `eaag_fp004_controlled`, numeric loopback only.
- Proposed port `55484`: availability unverified, not reserved.
- If Docker is chosen: container `eaag-fp004-controlled-pg`, volume
  `eaag-fp004-controlled-pg-data`; no existing resource reuse.
- Synthetic data only. Runtime candidate `eaag_s03_identity`; new narrow
  platform Audit participation requires review.
- Existing migration baseline `s072_001` is **insufficient** for platform Audit.
  No new revision approved/prepared. Never run `upgrade head` by assumption.
- Credentials require a reviewed interactive channel, no DSN/password in argv,
  configuration JSON, logs or evidence.

## Safe local preflight (no connection)

Maintained fail-fast preflight (Codex has not run it):

```powershell
.\scripts\fp004-postgresql-owner-validation.ps1 -Stage Preflight -Port 55484
```

Its expected outcome is a nonzero STOP identifying the implementation blocker,
not a successful protected validation. It cannot create or mutate resources.

Owner may run from repository root:

```powershell
$ErrorActionPreference = 'Stop'
$branch = git branch --show-current
if ($LASTEXITCODE -ne 0 -or $branch -ne 'main') { throw 'Baseline branch mismatch' }
$head = git rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $head -ne '099b56a421fb09cc192366299a02b187d0eac159') {
  throw 'Baseline HEAD mismatch'
}
$tree = git rev-parse 'HEAD^{tree}'
if ($LASTEXITCODE -ne 0 -or $tree -ne '4219a140278078bc6d36c95256f84f5056296598') {
  throw 'Baseline tree mismatch'
}
$listener = Get-NetTCPConnection -LocalPort 55484 -State Listen -ErrorAction SilentlyContinue
if ($listener) { throw 'Proposed FP004 port occupied; do not silently select another' }
throw 'STOP: platform Audit, target verifier, migration and protected harness not ready'
```

Runnable creation/migration commands are intentionally withheld: accepted
provisioning is tied to the historical target. A maintained protected PowerShell
harness remains incomplete until capability review and additive adapter work.
This plan does not substitute for that missing implementation.

## Protected stages and exact pass/fail criteria

Each protected stage requires Owner authority. Fail fast on native exit codes,
identity/marker/revision mismatch, secret disclosure or unexpected effects.

| Stage | Required action | Pass criteria |
|---|---|---|
| A | Verify baseline and preservation inventory | Exact HEAD/tree; protected/excluded bindings unchanged |
| B | Verify new target/port/container/volume identities | No collisions or historical target reuse; verify port immediately before bind |
| C | Separately authorize/create isolated target and roles | Unique database/marker; no runtime owner/superuser/BYPASSRLS/role escalation |
| D | Review/apply exact additive migration | `s072_001` plus approved new revision/source hash; historical artifacts unchanged |
| E | Start explicit PostgreSQL runtime | Config target verifies; outage fails startup/readiness, never Memory |
| F | Interactive synthetic bootstrap | One account/verifier/fixed grant/canonical Audit under one physical commit |
| G | Non-resetting shared persistence contracts | Real Argon2 correct/wrong/unknown/disabled/throttled; identical HTTP/security rules |
| H | Verify durable Audit | Ordered canonical events/integrity verified, no secrets/external delivery |
| I | Stop/restart owned application with same target | Account/verifier/Audit survive; repeated bootstrap denies without duplicates |
| J | Check session after restart | Accept only live active same-version non-revoked session |
| K | Revoke/restart/retry retained old credential privately | Still denied, no raw cookie in output/evidence |
| L | Throttle recovery/concurrency/restart | Restart preserves admission state and approved boundary semantics |
| M | Approved audit-failure injection | No required session/grant/revocation mutation commits without Audit |
| N | Capability/RLS/foreign tenant/context negatives | No new direct table grants; cleared local context; identity headers not authority |
| O | Recheck preservation; save sanitized evidence | Exact bindings; actual results, skipped checks never PASS |
| P | Stop only owned runtime/resources | Preserve validation database/volume/evidence; no automatic reset/destruction |

C–P: **PLAN ONLY, NOT EXECUTED**. Non-resetting persistent contracts,
fault-injection and executable workflow remain to implement. Expiration must
use the injected Clock port in controlled tests, never change the system clock.
