# FP005-S06 independent final lab validation work package (H04)

Status: **SOURCE_PREPARED_PENDING_OWNER_VALIDATION** (S06-AD-054/058/059/065).
This package never touches the retained Engineering Lab, historical FP004
target, credentials or volumes. No operational execution was performed by the
agent. Gate A BLOCKED, Production DISABLED, S07/S08/FP006 NOT_STARTED.

## 1. Clean installation target

Proposed independent identity: container `eaag-final-fp005-20261217`, volume
`eaag-final-fp005-20261217-data`, owner label `eaag.final.fp005.20261217`,
image `postgres:17.7-bookworm` (verified local image digest
`sha256:52d5e34fcf5c882a859c1269963b35bdc7dcc2814ef0a0de6b8b408b2eb09db1`),
loopback `127.0.0.1` port `55486` (must be verified free immediately before
bind), database `eaag_fp005_final_controlled`, marker
`eaag-fp005-final-controlled-synthetic-only-v1`, provisioner
`fp005_final_provisioner`, server version `170007`, and a newly recorded
`pg_control_system()` cluster identity that must differ from retained
`7720300443366457382`. Credentials are generated only into a new
user-ACL-restricted external directory and never committed or echoed.

Plan: preflight unique names/port/image digest and absence of retained/FP004
resource reuse; create labelled volume/container; initialize the empty database
through the guarded FP005 branch `s02_001 -> ... -> fp005_003` and advance
through `fp005_004`, `fp005_005`, `fp005_006`, `fp005_007` using authoritative
wrappers and preserved SQL hashes; verify exact ledger head `fp005_007`, every
role envelope, RLS enable/force flags, constraints, canonical Audit/outbox
integrity, management readiness and the relevant security/capability contracts.
No historical migration rewrite, release wrapper on the wrong marker, or
automatic reset is permitted.

Prepared implementation: `infrastructure/database/development/fp005-final-lab.json`
hash-pinned by the explicit `final-fp005-v1` profile in
`scripts/fp005_final_profile.py` (base `scripts/fp005_development_lab.py` default
unchanged; `scripts/fp005_final_profile_plugin.py` applies the final profile
before pytest collection); `scripts/fp005_final_lab.py` implements guarded
preflight/create/initialize/advance/verify/inspect/run-tests/destroy with exact
tokens. `verify` checks
cluster != retained, ledger `fp005_007`, role login/privilege envelope,
RLS/FORCE RLS, approval/intent constraints, SECURITY DEFINER management
functions, canonical Audit/outbox linkage, management readiness, graph heads and
migration source hashes. `run-tests` runs `tests/eng_lab` under the final profile.
No target or container was created by the agent.

**Resolved by S06-AD-058/062 and fp005_008:** the historical FP005 wrappers
(`fp005_000`..`fp005_007`) remain byte-for-byte pinned to the retained target.
The additive verified target adapter `scripts/fp005_migration_adapter.py`
verifies pinned wrapper/SQL hashes, target/Docker/cluster/ledger/role/schema
contracts and executes the original authoritative SQL bytes on the unique final
target; it never rewrites wrappers or monkeypatches historical source.
`scripts/fp005_final_lab.py` now has explicit phases/actions: `preflight`,
`create`, `initialize` (empty DB + base schema to `s072_001`), `migrate`
(adapter `fp005_000`..`fp005_008`), `verify` (ledger `fp005_008`, role/RLS/
definer/chain-state/readiness/outbox, old unbounded API revoked), `preserve`
(clean-install evidence), `run-tests` (isolated `tests/eng_lab`), and separately
tokenized `destroy`. The graph heads are `fp004_002` and `fp005_008`.
Historical wrapper/SQL source hashes (including `fp005_007` wrapper
`7daa017e...` and SQL `2f24940b...`) are preserved and verified by tests and
the adapter.

## 2. CAP-19 audit capacity exhaustion and recovery

Authoritative limits found in migrations: platform canonical Audit capacity is
4096 immutable platform events (`SQLSTATE 53000`); organization Audit backlog
capacity is 1024 undelivered outbox rows (`delivery_state<>'acked'`), with
`audit.recover` only returning expired claims to `pending` and `ack` releasing
backlog capacity; quarantined/claimed rows still consume capacity. No existing
function frees platform event capacity or deletes/archives canonical history.

**H04 isolated capacity target/profile:** `infrastructure/database/development/
fp005-capacity-lab.json` (hash-pinned `capacity-fp005-v1`, port `55488`, database
`eaag_fp005_capacity_controlled`, unique container/volume/owner/marker/
provisioner) is separate from retained and final targets. All actual capacity
phases require explicit tokens via `scripts/fp005_capacity_validation.py` and
`scripts/fp005_h04_owner_validation.ps1`:

- `tests/final_lab/test_fp005_historical_capacity.py`: runs only at ledger
  `fp005_007` on capacity target; fills to 4096 using authoritative Identity
  append, confirms next append `53000` no partial event/outbox, and confirms
  actual management create at 4096 rejects with full rollback; this is
  historical characterization only.
- `scripts/fp005_capacity_validation.py migrate008`: activates verified adapter
  `fp005_007 -> fp005_008` and proves historical Audit/outbox prefix SHA
  preservation.
- `tests/final_lab/test_fp005_post_capacity.py`: runs at ledger `fp005_008`;
  verifies bounded pages/chain anchor/incremental full chain/outbox fault
  rollback/role+isolation denials/old API denial; actual management create at
  4096 succeeds producing 4099 events; 130 further authorized Identity events
  produce 4229 events and at least 66 bounded pages; full incremental chain and
  all outbox/pending checks pass.
- `tests/final_lab/test_fp005_capacity.py`: organization backlog test on
  capacity target; authoritative SQL accepts maximum 1024 undelivered (1023 +
  one accepted = 1024), next append rejects `53000` atomically; replay `23505`
  conflict; expired-claim recovery does not free capacity; quarantined/claimed
  consume capacity; authorized ack releases exactly one slot; subsequent append
  succeeds. `scripts/fp005_final_capacity.py` from H03 remains historical
  prepared tooling and is not the H04 capacity workflow.

**Owner decision/limitation:** no platform claim/ack/quarantine/recovery or
archival/retention lifecycle is added; platform outbox remains mandatory
pending obligation validated per page. Host disk exhaustion is not deliberately
tested; storage/resource failure is documented fail-closed with bounded
outbox-integrity fault injection. Separate cleanup authorization is required.

## 3. FP004 PostgreSQL coverage decision (resolved under S06-AD-059)

All 19 original `PostgreSQLContracts` tests (10 inherited + 9 specific) are
required preservation evidence; test bodies, assertions, negative controls,
identities and opt-in condition (`EAAG_FP004_RUN_POSTGRESQL == "1"`) are
preserved. This is a separate disposable FP004 target with its own profile,
database, marker, port, credentials and cluster identity:

- `infrastructure/database/development/fp004-final-lab.json` (pinned
  `fp004-final-v1`): container `eaag-final-fp004-20261217`, volume
  `eaag-final-fp004-20261217-data`, owner label `eaag.final.fp004.20261217`,
  port `55487`, database `eaag_fp004_final_controlled`, marker
  `eaag-fp004-final-controlled-synthetic-only-v1`, provisioner
  `fp004_final_provisioner`, runtime-generated cluster identity (must not equal
  retained or either FP005 cluster), credentials in an external ACL-restricted
  `fp004-final-<owner>` directory.
- `scripts/fp004_final_lab.py` guarded phases with tokens: preflight, create,
  initialize/base `s072_001`, migrate (`fp004_001`/`fp004_002` via
  `scripts/fp004_migration_adapter.py`), verify, preserve evidence, run-tests
  (`PostgreSQLContracts`, requires exact `19 passed`, no skips/errors, records
  all 19 node ids), separately tokenized destroy.
- `packages/persistence/src/eaag_persistence/fp004_final_target.py` and
  `fp004_final_configuration.py` provide explicit final-target verifier/store;
  `CanonicalIdentityStore` supports explicit `fp004`/`fp005` target contracts
  without changing historical default behavior.
- Protected test minimal profile injection under S06-AD-059: only imports/port/
  verifier selection are conditional on `EAAG_FP004_FINAL_PROFILE ==
  "fp004-final-v1"`; no assertion was changed. Historical `fp004_001/002`
  wrappers/SQL and protected `scripts/fp004_postgresql.py` remain byte-for-byte
  unchanged. Never execute FP004 wrappers against an FP005 target or FP005
  adapters against the FP004 target.

## Explicit authorization boundaries

Explicit authorization required for every operational phase. Operational
execution remains Owner-only with exact phase tokens: retained
migration advance (`ADVANCE-RETAINED-FP005-007-TO-008-001`), independent FP005
create/initialize/migrate/preserve/run-tests, independent FP004 create/initialize/
migrate/preserve/run-tests, capacity provisioning/historical characterization/
migration/post/organization validation, and separately authorized cleanup for
each target. No phase automatically continues from non-destructive validation
into destructive capacity work or cleanup. Before any operational phase the
R01 hardened orchestration validates candidate integrity and runs the
non-operational centralized bootstrap preflight (interpreter, authorized source
roots/origins, external dependencies, entry points and dynamic capability; no
DB/Docker/migration). Gate A remains BLOCKED, Production DISABLED,
S07/S08/FP006 NOT_STARTED.
