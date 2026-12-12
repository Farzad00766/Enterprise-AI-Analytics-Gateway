# Slice 07.2 secret and Audit threat model delta

Extends the [Slice 07 threat model](slice-07-secret-threat-model.md) and
[Slice 07.1 delta](slice-07-1-secret-threat-delta.md). Offline verification status is recorded;
PostgreSQL tests are authored but unexecuted and are never listed as verified mitigations.

| Threat and precondition | Asset / boundary | Preventive / detective controls | Verification status and residual risk |
|---|---|---|---|
| Fabricated initiating or executing actor | Dual-actor Audit event | Typed `AuditActor`, distinct authenticated actors, no fabrication, no field overloading | Offline domain tests pass; durable dual-actor storage unexecuted |
| Actor-role substitution or confused deputy | Requester vs workload attribution | Fixed `INITIATOR`/`EXECUTOR` roles, distinct principals, independent policy decisions per subject | Offline broker tests pass; live PEP/PDP composition unchanged |
| Cross-tenant Workspace attribution | Workspace ownership fact | `audit.workspace_owned` reads `organization.workspaces`; caller pairing never trusted | Offline memory ownership tested; SQL capability unexecuted |
| Incorrect historical actor reconstruction | Frozen `v1alpha1` records | Version discriminator; actor columns NULL for v1alpha1; no backfill | Offline reconstruction tests pass |
| Unsupported schema version | Reconstruction boundary | `UNSUPPORTED_REPRESENTATION`, never corruption | Offline tests pass |
| Lossy canonicalization | Digest boundary | `canonical_bytes_v2` includes both actors + Workspace; distinct inputs produce distinct digests | Offline digest tests pass |
| Mixed-version chain corruption | Organization chain | One chain, predecessor linkage across versions, version-aware digest | Offline chain tests pass |
| Privileged append credential misuse | Trusted database boundary | Narrow capabilities; no direct table access; INT-R03 remains open | Source-reviewed; production trust boundary unresolved |
| Stale integrity-status read | Admission gate | Status + append share the Organization advisory lock (6061) | Source-reviewed; concurrency unexecuted |
| Block/admission race | Provider-effect boundary | Block that wins before admission denies; committed intent not recalled | Offline block-before-admission tested; live race unexecuted |
| Protected effect after a known block | Secret provider | `protected_append_v2` denies when a block exists | Offline admission denies; SQL unexecuted |
| Cross-Organization denial of service | Independent Organizations | Blocks are per-Organization; unaffected Organizations proceed | Offline independence tested |
| Revocation blocked by Audit outage | Handle lifecycle | `revoke_failsafe` applies local transition before Audit attempt | Offline outage test passes |
| Unauthorized emergency revocation | Authority boundary | Authority resolution still required; authority outage is not bypassed | Offline denial/authority-unavailable tests pass |
| Emergency revocation used to bypass policy | Provider boundary | Revocation is privilege-reducing only; no issue/renew/redeem path | Offline tests pass |
| False durable Audit claims | Evidence boundary | Typed `RevocationOutcome`; `UNCONFIRMED` never reported as confirmed | Offline tests pass |
| Lost reconciliation evidence | Local evidence buffer | Bounded sanitized reconciliation; loss on restart is documented | Offline capacity test passes |
| Reconciliation duplication | Deduplication boundary | No durable journal introduced; process-local only | Documented, not solved |
| Secret leakage through actor fields | Sensitive-data boundary | Actor fields are typed principal references; canary scans pass | Offline canary tests pass |
| Authority change after final admission | Provider-effect boundary | Documented local boundary; no distributed fencing | Unresolved by design |

No threat listed here is marked as mitigated by an unexecuted PostgreSQL test. Production workload
identity, provider security, key custody and durable emergency reconciliation remain open
(VAL-013/016/017, INT-R03).
