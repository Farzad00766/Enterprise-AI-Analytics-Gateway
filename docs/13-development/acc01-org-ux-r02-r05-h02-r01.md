# H02-R01 — Docker connectivity correction

Status: **ACC-01-ORG-UX-R02-R05-H02-R01_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Scope: Owner's H02-R01 connectivity correction under the existing
`ORG-R05-H02-OWNER-AUTH-001` / VAL-AD-001 validation infrastructure authority.
Gate A BLOCKED; Production DISABLED. No engineering acceptance or future
ACC-01-IAM/ACC-02 implementation is claimed.

## Evidence and cause

Baseline candidate `f0de2845794cf108f39af1e124ffefff9320386ac77fe0479ddd42a2149ae30e`
is archived byte-for-byte as `docs/acc01-org-ux-r02-r05-h02-source-delta.json`.
Owner reports candidate integrity, orchestration, 120/120 domain/backend,
392/392 regression, 67/67 Memory HTTP, contracts and Console checks passed.
These are historical Owner results, not execution of this correction.

Owner's Docker Engine 28.5.1 / Compose v2.40.3-desktop.1 created a healthy
PostgreSQL container on a bridge with `Internal=true`, requested
`127.0.0.1:0 -> 5432/tcp`, but reported an empty effective binding list.
The complete creation path first creates/waits for Compose resources, binds
their exact IDs, then checks image, network, effective ports, mounts and image
digest. It fails on the empty effective bindings before recording a host port
or performing PostgreSQL attestation. This explains the reported
`environment-create; sqlstate=unknown`: container health is not proof of
published-host connectivity. The earlier guard did not expose a specific reason.

The source/evidence support the internal-network/publication incompatibility on
the Owner's Docker setup; this is not a newly reproduced Docker experiment.
No tests, validators, Docker, SQL, connections, credential generation, migrations,
cleanup, dependency installation or Git operations were performed by the assistant.

## Corrected topology and guards

The validation Compose network now explicitly uses `driver: bridge`,
`internal: false`. PostgreSQL still requests a dynamically allocated port on
exactly `127.0.0.1`. Both creation and subsequent observations use the same
topology verification:

- Exactly the run-owned network; exact attachment NetworkID, bridge driver,
  non-internal flag, no host/default/none mode and no additional attachments.
- The network has exactly the owned PostgreSQL endpoint.
- Exactly one effective TCP mapping for 5432; exactly one binding; host IP
  literally `127.0.0.1`; decimal assigned port in 1024–65535.
- Reject zero, wildcard/IPv6/external addresses, extra port mappings and all
  retained/historical controlled ports (55485–55489) and application port 8765.
- Preserve exact labels, candidate/project/run/resource IDs, image reference
  and digest, database data-volume mount, credential and independent SQL
  cluster/identity checks. No target is adopted merely because it is healthy.

**Outbound implications:** a non-internal bridge is not equivalent to an
internal network. It can provide outbound routing/NAT to destinations reachable
from the Docker host. This package provides dedicated resource/network
membership and loopback ingress isolation, **not an egress-denial sandbox**.
It does not add host firewall rules, proxy arbitrary traffic, expose application
services, pass retained credentials or connect validation tooling to retained
endpoints. If network-level egress restriction is additionally required, the
Owner must enforce it outside this harness; `internal:false` alone does not.
Docker-daemon administrators remain trusted and can alter attachments; fresh
observation checks detect unexpected membership but are not a daemon sandbox.

## Legacy failed topology — cleanup only

The corrected verifier intentionally rejects the old internal/no-publication
topology. Separate `Legacy-Recover` / `Legacy-Cleanup` actions support **only**:

```text
run: nexus-val-df660b753b7f4bcd9da08ce85719825c
candidate: f0de2845794cf108f39af1e124ffefff9320386ac77fe0479ddd42a2149ae30e
```

They preserve the candidate, run, recorded IDs and labels. They never reconnect
the container, publish a port, install/migrate schemas, create fixtures or reuse
the Plan for validation. A new successful integration run needs a fresh Plan.

Before any SQL or disposal, the legacy observer requires a complete bound
ownership manifest, exact labels/IDs, pinned image/digest, healthy running
container, exactly the dedicated internal bridge, its sole owned endpoint, no
effective published port and exactly the original data/secret mount set.

When host connectivity is absent, Owner-executed tooling runs a **fixed** psql
command in the owned container, over TCP `127.0.0.1:5432`, authenticating as
`nexus_validation_owner`. The password is read inside the container from the
already mounted bootstrap secret, not printed, placed in Docker argv or copied
into evidence. It does not use a trusted Unix socket or change authorization.
The psql RC file is disabled, errors stop execution, session defaults to
read-only, and the fixed SQL uses `BEGIN READ ONLY` / `ROLLBACK`.

The read-only query checks database, session/current identity, server version,
internal port, TCP client address, read-only transaction, SCRAM-only host HBA
rules, a non-retained cluster and an empty unmarked pre-install database.
Docker ownership is rechecked after SQL. The cluster and sanitized
`legacy-attestation.json` are recorded without inventing a host port or declaring
behavioral success. A changed cluster, missing bound ID, unexpected schema,
authentication failure or ambiguous resource leaves cleanup pending.

Legacy cleanup reattests before preserving its preflight proof, then reuses
the exact-ID cleanup journal and per-resource ownership checks. Journals also
bind the connectivity mode; normal and legacy proof cannot be mixed.
After container removal, an interrupted disposal resumes from its durable proof,
not from a nonexistent SQL endpoint. Evidence remains on disk; known validation
credential files are disposed only after resource cleanup. No retained deletion,
prune, wildcard disposal or label rewriting is permitted.

## Sanitized diagnostics

`failure.reasonCode` and CLI `reason=` use a closed vocabulary:

| Code | Meaning |
|---|---|
| DOCKER_RESOURCE_CREATION_FAILED | Compose creation/start/wait failed |
| PORT_PUBLICATION_MISSING | No effective PostgreSQL binding |
| UNEXPECTED_NETWORK_TOPOLOGY | Wrong driver/network/membership/port set |
| INVALID_LOOPBACK_BINDING | Non-loopback, invalid/multiple or forbidden port |
| TARGET_CONNECTIVITY_FAILED | PostgreSQL connection/container-local psql failed |
| OWNERSHIP_ATTESTATION_FAILED | Resource/target/identity/evidence proof rejected |
| VALIDATION_OPERATION_FAILED | Other failure without exposing exception text |

Existing step and sanitized SQLSTATE remain. Raw process output, inspections,
passwords, connection strings and SQL parameter values are never printed.

## Owner execution

### 1. Focused source regression and full source checks

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$python = 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
$oldPythonPath = $env:PYTHONPATH
try {
    $env:PYTHONPATH = @(
        "$PWD\packages\domain\src", "$PWD\packages\application\src",
        "$PWD\packages\persistence\src", "$PWD\apps\control-plane\src",
        "$PWD\scripts"
    ) -join [IO.Path]::PathSeparator
    & $python -B -m pytest -q -p no:cacheprovider tests/fp005/test_isolated_validation.py
    if ($LASTEXITCODE -ne 0) { throw 'STOP: focused regression failed.' }
} finally { $env:PYTHONPATH = $oldPythonPath }
foreach ($stage in @('SourceContracts','MemoryHTTP','Console')) {
    & pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
        -OwnerRun -Stage $stage -Python $python
    if ($LASTEXITCODE -ne 0) { throw "STOP: $stage failed." }
}
```

### 2. Guarded legacy recovery, then cleanup

```powershell
$legacy = 'C:\Users\user\AppData\Local\Temp\opencode\nexus-validation-owner-da299678d207441e940240077b5a4a53\nexus-val-df660b753b7f4bcd9da08ce85719825c'
& pwsh -NoProfile -File .\scripts\acc01-isolated-owner-validation.ps1 `
    -OwnerRun -Stage Legacy-Recover -Python $python -Directory $legacy
if ($LASTEXITCODE -ne 0) { throw 'STOP: ownership unresolved; leave legacy cleanup pending.' }
& pwsh -NoProfile -File .\scripts\acc01-isolated-owner-validation.ps1 `
    -OwnerRun -Stage Legacy-Cleanup -Python $python -Directory $legacy
if ($LASTEXITCODE -ne 0) { throw 'STOP: preserve legacy proof/journal; no broad deletion.' }
```

After an interrupted **legacy cleanup**, rerun only the exact Legacy-Cleanup
command; do not require Legacy-Recover after its container has been removed.
Do not run normal Recover/Cleanup against this old topology. If ownership cannot
be proven, the bounded action fails closed with a reason code and leaves resources.

### 3. Fresh isolated validation — never reuse `$legacy`

```powershell
$image = 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd'
$planned = @(& pwsh -NoProfile -File .\scripts\acc01-isolated-owner-validation.ps1 `
    -OwnerRun -Stage Plan -Python $python -Image $image)
if ($LASTEXITCODE -ne 0 -or $planned.Count -ne 1) { throw 'STOP: fresh Plan failed.' }
$run = [string]$planned[0]
if ($run -ceq $legacy) { throw 'STOP: failed Plan must not be reused.' }
& pwsh -NoProfile -File .\scripts\acc01-isolated-owner-validation.ps1 `
    -OwnerRun -Stage Run -Python $python -Directory $run
if ($LASTEXITCODE -ne 0) { throw 'STOP: fresh integration failed; preserve evidence.' }
```

Normal recovery/cleanup commands remain available **only for new topology**
runs using `-Stage Recover` and `-Stage Cleanup`. Use `-KeepEnvironment` on the
initial Run to retain a successful environment for diagnosis rather than dispose
it automatically. Failed validation is never accepted. Retained structural and
runtime stages remain gated by the sealed evidence/cleanup prerequisites and
the [H02 four-stage workflow](acc01-org-ux-r02-r05-h02.md); they are not executed
by this correction. No Fresh, All, retained reset or historical replay.

## Inventory, tests and limitations

Changed: validation Compose; Docker adapter; new cleanup-only legacy adapter;
isolated runner; isolated Owner wrapper; existing isolated regression module;
H02/current handoff and validation register; VAL-AD-001 clarification; H02
baseline archive and current candidate manifest. Exact paths/sizes/SHA-256 are
recorded in `docs/acc01-org-source-delta.json`.

Focused tests are authored for bridge topology, valid dynamic publication,
empty/missing bindings, wildcard/external/forbidden ports, additional attachments,
legacy authenticated read-only recovery, ambiguous ownership, candidate-bound
cleanup and sanitized codes. All pre-existing tests remain.
No product source, database authorization, fixture semantics, triggers/RLS or
frozen migration source changed. Owner execution must verify Docker behavior,
container-local SCRAM attestation, cleanup/recovery and the subsequent R02 suite.
