# ACC-01 bounded Owner engineering acceptance

Date: 2026-12-19. Authority: Owner's explicit final acceptance/publication-preparation
instruction following successful consolidated validation (Owner-reported exit 0).

## Disposition

- **ACC-01_ENGINEERING_ACCEPTED**
- **ACC-01_OWNER_RUNTIME_VALIDATED**
- **ACC-01_MEMBERSHIP_UPGRADE_VALIDATED**
- **ACC-01_PENDING_GIT_PUBLICATION**
- **ACC-01-UI_NOT_STARTED**

Acceptance is limited to the tested ACC-01 controlled development/demo integration.
It is not full FP005 acceptance, production approval, enterprise-hardening closure,
visual/UI acceptance or permission to start another package.

## Immutable candidate and evidence

Validated manifest: `docs/acc01-source-delta.json`, 52 file rows, SHA-256
`6ac3da9064f4916c73393ba716cf3a85b9b7ca02c4645618e6d044975d25a1d9`.
All 52 current file hashes matched before this documentation overlay was authored.
The manifest is preserved byte-for-byte, including its historical pending-status
language. This acceptance supersedes that status; it does not rewrite the evidence.

Owner evidence directory:
`C:\Users\user\AppData\Local\Temp\opencode\acc01-validation-e077c086d07345c481180ddf2edd7cfd`.

| Artifact | SHA-256 |
|---|---|
| report.json | f16d70cf5a31e6ccab7e26a3596430e13f91034f45b5eb1af5f9576be41d216d |
| source-validation.json | 6709cae66a76ad104edc93a23937c1937dde43fdde4391d2979f78033c8f9551 |
| source-contracts.junit.xml | a0b029a95557d8a109b921063c8b455608f4737bf0f2c0be384a936c66a1fdb7 |
| foundation.json | 92c73e66fb69eb56d4ca20cf3dc41daa1f278d0cef82c95b9ab2a550be057af5 |
| membership-upgrade.json | 3707c969140e1edcb50afcf109ae877ef47f75948ba221e127bc780fea7e5a1c |
| durable-http-resume.evidence.json | ccb30f44f05b612afae6b99b50dbcf15358712e89bf077b2b06d3181264981d9 |
| restart-state.evidence.json | 9864e6aac49a48355730d2923af901bdd590827b461c247bd4e68cddb52c1c11 |
| outage-unavailable.evidence.json | ca4df111aef2b5e17506968d7a12f87b4e52c9ba4de44084162d3f7b67e31a87 |
| outage-recovered.evidence.json | 7b5cdd45d8e0e913b4e796bdf3d7674584f3de2f6bc184aadc897568d9ab4420 |

Recorded stdout/stderr byte lengths and SHA-256 values were independently
reconciled against report.json. JUnit and Foundation hashes match the
source-validation report. Source, upgrade and final reports bind the same
candidate. Four probe files match the report inventory and their own counts.
compose.env is external local configuration, not publication material; its
contents are not reproduced. Interactive password streams were not captured.
No tests, builds, Docker/database commands, migrations or runtime operations
were performed during reconciliation.

## Results

| Validation | Reconciled result |
|---|---|
| SourceContracts / JUnit | 358 tests, 0 failures, 0 errors, 0 skips; 1 existing TestDatabase collection warning |
| Foundation | passed; 0 errors/warnings; 363 OpenAPI examples |
| Membership upgrade | exit 0; acc01_002; membershipExecute=true; original install evidence preserved |
| Runtime integrity | expected=image=container fingerprint; 291 inputs |
| Durable resume | 38 passed, 0 failed/skipped |
| Restart | 10 passed, 0 failed/skipped |
| Dependency outage | 3 passed, 0 failed/skipped; command exit 0 |
| Recovery | 10 passed, 0 failed/skipped |
| Existing bootstrap | deliberately not rerun |

Runtime fingerprint:
`c1ca3369f4f22a6411abeb94603ac864d036b556e1e6c17331caf37dd7675cea`.
Image ID:
`sha256:2e81c93b592db3482426e6538c272caacb4da70c7d9c1ebd2da8f2f52569f831`.
The app alone was rebuilt/recreated. Migration hash:
`77f4aa4144c335d4dd66408929c9ea2bc79b1a131dd6e35320e5f28964402486`.
Task: `acc01-7eab8fbbf0784d6ab757eddeca657a9d`;
cluster: `7720967072081985574`.

## Preservation and security boundary

The successful resume discovered both existing task-owned organizations and
workspaces without creation steps, then performed the intended rename/lifecycle
journey. Exact resource versions/names were checked through the public API and
checkpoint-based restart/recovery verification. The original task/cluster were
retained, bootstrap was skipped, and upgrade evidence reports preservation of
historical install evidence. Outage stop/start output identifies the same
PostgreSQL container. This supports preservation within the tested scope, not
a before/after forensic checksum of every database row, credential or volume.

Tested runtime denials include owner-pair mismatch, unknown/missing organization,
duplicate selectors, caller authority headers, stale revision, revoked session,
suspended contexts and owner-pair checks after restart/recovery. The membership
ACL is explicitly verified after upgrade. The guarded migration checks narrow
function authority, safe role configuration, no tenant-table privilege expansion
and no PUBLIC execution before commit. These are command/code-bound postconditions,
not a separately archived comprehensive ACL dump.

Atomic mandatory Audit and Policy boundaries are retained in the validated
implementation and included source regressions. This run does not independently
prove every Audit rollback, tamper, concurrency or enterprise security criterion.
The report's runtimeAcceptanceGranted=false is the pre-reconciliation workflow
default; this separate Owner-authorized record supplies bounded acceptance.
Its fp005Accepted=false and productionAllowed=false remain authoritative limits.

## Resolved blockers and remaining obligations

Closed for tested ACC-01: durable composition/deployment blockers, bootstrap and
probe contract defects, dotted-step diagnostics, management autobegin/isolation
failure, stale-image verification gap, discovery membership ACL mismatch,
read diagnostic/counter inconsistencies, and remaining tested durable journey.

Not supplied by this Continue run: fresh acc01_002 reconstruction, a separate
Console/MemoryHTTP stage, settings-update live journey, exhaustive A01-A55
reconciliation, independent full FP004/FP005/capacity/security suites, comprehensive
Audit/concurrency proof, UI visual/accessibility/RTL/responsive acceptance,
production/SLO/air-gap/enterprise-hardening evidence. Source tests and image build
do not substitute for these missing broader acceptance proofs. These do not
prevent this bounded Owner acceptance; they remain mandatory for the scopes
that require them. No full FP005 or first-release milestone is promoted.

Gate A BLOCKED; production DISABLED; all existing VAL/security/Secret/Audit gates
and accepted historical debts remain unchanged. ACC-01-UI remains NOT_STARTED.
The temporary evidence directory needs durable Owner-controlled archival.

## Publication boundary

[Publication overlay and exact inventory](../acc01-publication-overlay.json)
distinguishes the immutable validated candidate from subsequent documentation
changes. No runtime source was changed for publication preparation. Documentation
overlay checks were not executed as tests/Foundation; Owner review remains.
No staging, commit or push was performed. Shared roadmap files contain prior
Owner work: inspect their complete diffs before publishing, and use selective
staging if those prior changes belong to a separate publication.

Proposed commit message:
`feat(acc01): publish Owner-validated durable management integration`
