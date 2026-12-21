# ACC-01-ORG-UX-R02-R05-H01 — authorized fixture execution blocker

Status: **ACC-01-ORG-UX-R02-R05-H01_BLOCKED_AUTHORIZED_FIXTURE_EXECUTION**.
Authorization: `ORG-R05-H01-OWNER-AUTH-001`.
Gate A remains BLOCKED; Production remains DISABLED.
No tests, validators, database connections, SQL, migrations, Docker/runtime,
dependency installation or Git operations were executed by the assistant.

## Baseline and evidence boundary

Owner-specified source baseline: `ACC-01-ORG-UX-R02-R05-D01`, manifest SHA-256
`56413a8556973a8d0629d3b6f1a70af5a09aeae6c5a810d061bebac14c31937f`.
It is archived byte-for-byte at
`docs/acc01-org-ux-r02-r05-d01-source-delta.json`.

Owner independently verified the task at revision `acc01_004`, with both
`acc01_005` discovery functions absent after rollback:

- Task: `acc01-7eab8fbbf0784d6ab757eddeca657a9d`.
- Cluster: `7720967072081985574`.
- Failure: operation `rollback-only-projection-parity`, step
  `fixture-principals-memberships`, SQLSTATE `42501`, transaction `rolled_back`.
- Previously reported validation: Source Contracts PASS; 79/79 domain/backend;
  392/392 regression; 67/67 Memory HTTP; Foundation PASS (365 examples);
  Console typecheck/tests/build PASS.

These are Owner-reported baseline facts, not newly executed validation.
No protected config, credential file or retained-target connection was accessed.

## 1. Confirmed source-level root cause

`scripts/acc01_org_ux_r02_upgrade.py` authenticates as `acc01_provisioner`,
starts its root transaction, applies the additive SQL, and invokes
`verify_parity(connection)` **before migration commit**.

`scripts/acc01_org_ux_r02_parity.py` inserts real synthetic Identity principals
and then directly inserts their Organization memberships. At that point,
`identity.principal_eligibility` can see each inserted principal in the same
transaction.

The effective guard source is
`infrastructure/database/migrations/versions/fp005_006_management_capability.sql`,
`governance.coordinated_writer_guard()`, lines 259–285:

- It computes `actual_principal` by calling the owning
  `identity.principal_eligibility(NEW.principal_id)` projection.
- For actual principals or coordinated Organizations, it rejects any
  `session_user` outside `eaag_s041_coordination`, `eaag_fp005_management`,
  `eaag_s02_migrator`, `eaag_s02_admin`, raising `42501`.
- `acc01_provisioner` is not in that list. Being a superuser does not remove this
  explicit PL/pgSQL exception.
- `SET ROLE` / `SET LOCAL ROLE` change effective role, **not `session_user`**.
  SERIALIZABLE isolation or additional column/EXECUTE privileges alone cannot
  satisfy the session-identity check.
- The coordination/management writers additionally require SERIALIZABLE, and
  membership INSERT additionally requires an **active** principal.

This explains the reported membership-step failure without attributing it to
missing read privileges or RLS SELECT policies. Runtime trigger definition was
not fetched by the assistant; the explanation is confirmed against effective
migration source and is consistent with the Owner's reported SQLSTATE/step.

## 2. Existing mechanisms inspected

| Mechanism | Existing source/contract | Why it does not satisfy complete rollback-only parity |
|---|---|---|
| Provisioner connection | `acc01_org_ux_r02_upgrade.py`; `acc01_migrate.py` | Can perform structural migration and create Identity rows, but the explicit session-user guard rejects protected membership writes for real principals. |
| Identity login | `acc01_migrate.py:184–192`; `acc01_target.make_role_url`; `FP005TargetVerifier.verify_on` | Can own Identity operations. Runtime profile forbids direct tenant/Audit table privileges and any role memberships. Cannot write Organization/Governance fixture tables or switch to a writer role. |
| Coordinated management login | `acc01_postgresql.py:89–154`; `FP005ManagementComposition`; `FP005TargetVerifier.verify_management_profile` | Legitimate SERIALIZABLE execution uses bound, authorized SECURITY DEFINER operations and mandatory Audit, not arbitrary fixture writes. It has no direct business table privileges or role memberships and no capability to insert all synthetic Identity principals, credentials and sessions. |
| Operator login | `FP005ManagementComposition.issue`; `fp005_007_management_execution.sql` | Issues bound approval/intent through its dedicated transaction. It is not a general Identity/Organization fixture writer or runtime read identity. |
| Execution owner | `fp005_007_management_execution.sql:363–379` | NOLOGIN capability owner, not an available fixture connection. Its narrow grants do not provide general Identity fixture insertion or the full membership/assignment revocation lifecycle. It cannot be made a session identity by SET ROLE. |
| Coordination store | `coordination.py:96–124` | Requires a connection genuinely authenticated as `eaag_s041_coordination`; uses the historical target verifier and coordinated participants. It is not an ACC-01 task-owned connection factory. |
| Legacy integration setup | `tests/integration/coordination/test_coordinated_postgresql.py:49–115` | Uses a separately opted-in legacy target and `.slice02-test/connections.json`; seeds some data in separately committed transactions. Those contents/targets were not accessed. This is not permission to reuse them or commit current fixtures. |

The task-owned installer creates its required roles as NOLOGIN/NOINHERIT/
NOSUPERUSER/NOBYPASSRLS, then makes **only** `eaag_s03_identity`,
`eaag_fp005_management` and `eaag_fp005_operator` LOGIN roles with the exact
existing runtime credential set (`scripts/acc01_migrate.py:143–174`).
Compose declares only the provisioner secret and those three runtime credential
files (`deployments/local/acc01/compose.yaml`). No existing ACC-01 coordination,
migrator or admin login credential contract was found.

`make_role_url` permits only those three runtime identities.
`FP005TargetVerifier.verify_on` rejects elevated runtime roles, inherited
privileges, role memberships and direct tenant privileges; its management
verification likewise rejects elevated roles, memberships and direct business
table access. Broadening these is both prohibited and a protected-source change.

## 3. Complete fixture lifecycle assessment

No existing repository-supported ACC-01 connection/mechanism satisfies all
operations plus the required runtime probe boundary in one rollback-only root.

| Fixture operation | Existing capability / remaining constraint |
|---|---|
| Organizations | Provisioner can seed isolated rows, but cannot then seed actual-principal memberships under the guard. Legitimate management creation requires its authorized inputs/approval and does not provide the other Identity fixture operations. |
| Human/service-account principals | Identity owns their storage; management execution has no general principal-creation capability. A second Identity connection cannot publish uncommitted rows to the management transaction. |
| Disabled principal case | The current harness inserts disabled principals before memberships. Even a genuine coordination/management session rejects a membership INSERT whose principal is disabled. A valid lifecycle would require membership while active followed by an authorized coordinated disable; changing only the connection name would not fix this. |
| Active/revoked memberships | Protected membership writes require the legitimate coordinated session/capability. Runtime Identity has no direct table authority. |
| Synthetic non-login credentials and sessions | Identity writes are required within the same root as business fixtures. No reviewed management capability supplies this arbitrary fixture setup. |
| Organization roles, permissions, assignments | Management has narrowly bound executors, not a general fixture DML capability. NOLOGIN owners are not approved writer sessions. |
| Assignment/membership revocation | Direct UPDATE under a provisioner session remains subject to protected writer checks for coordinated data. The full review cannot stop at the initial successful INSERT. |
| Session revocation | Identity authority is required, coordinated as applicable. A separate connection loses visibility of uncommitted fixture rows. |
| Runtime negative probes | Must execute with the intended runtime privileges; management cannot SET ROLE into Identity because the role-membership envelope forbids it. Testing as a broader writer would invalidate direct-access denial assertions. |

No fixture case, assertion or randomized identifier was removed. The current
24 principal projection cases, two timezone instants, negative authorization,
direct-access and all revocation probes are left unchanged pending a legitimate
execution design. No mocks replace behavioral coverage.

## 4. Transaction and identity blocker

Committing Phase A would solve visibility of the **migration objects** to a new
connection. It does not solve visibility of the **rollback-only fixture rows**.
PostgreSQL transactions on separate connections cannot read each other's
uncommitted writes. Sharing an engine, connection factory, transaction manager
or savepoint name does not share a physical root transaction.

The current task has no reviewed physical transaction that can both:

1. legitimately perform every Identity/Organization/Governance fixture mutation
   under the required authenticated session identity; and
2. run the read probes at the exact runtime privilege boundary, with no inherited,
   owner, superuser or BYPASSRLS authority invalidating negative assertions.

SET ROLE cannot solve the writer trigger; management-to-Identity SET ROLE is not
available under the accepted no-membership profiles. Session-authorization
impersonation, new credentials/users, trigger/RLS changes, committed fixtures and
new broad SECURITY DEFINER fixture capabilities are outside this authorization.
No such workaround is implemented or recommended.

**Selected authorized fixture mechanism: none found that meets the complete
approved contract. This is the explicit H01 stop condition.**
Resolution requires an already-authorized mechanism with evidence of its
capabilities/transaction boundary, or separately reviewed authorization for a
different validation design. Do not supply credential contents.

## 5. Migration/parity state machine — not implemented while blocked

The approved target design remains:

| Independently observed state / event | Required behavior after a safe mechanism is available |
|---|---|
| `acc01_004` | Guard structural Phase A; apply only frozen `acc01_005`; verify preservation/envelope; commit; independently observe ledger before Phase B. |
| Structural failure before commit | Roll back migration; record actual migration rollback separately from any fixture outcome. |
| Structural commit, parity pending or interrupted | Revision remains `acc01_005`; state is `ACC-01-ORG-UX-R02_MIGRATED_PENDING_PARITY`, not PostgreSQL validation or engineering acceptance. |
| `acc01_005` | Verify structure and run parity only; never replay additive DDL. Ledger/structure, not process memory or missing evidence, determine the branch. |
| Parity failure after migration commit | Preserve revision; record `ACC-01-ORG-UX-R02_BLOCKED_POSTGRESQL_PARITY`; rollback fixtures; permit only guarded verification/parity retry. Never report migration rollback. |
| Both phases passed | Record `ACC-01-ORG-UX-R02_POSTGRESQL_VALIDATED`, distinct from engineering acceptance, readiness and production authorization. |
| Unknown/mismatched ledger, objects, task or identity | Fail closed before effects. |

This table is an **unimplemented design obligation**, not a claim that the
existing CLI now provides this state machine. The existing upgrade/parity Python
and PowerShell scripts are unchanged. In particular, the existing R02Upgrade
still couples migration and parity, so it must **not** be presented as the new
Phase A. No partial refactor is delivered as H01 source-complete.

No new executable regression tests are authored because there is no authorized
execution mechanism against which to implement the required workflow. The
16 requested state/rollback/identity/diagnostic cases remain required if this
blocker is resolved. Existing tests and R05-D01 step diagnostics are unchanged;
no unexecuted tests are described as passing.

## 6. Exact changed-file inventory

Documentation/integrity only:

1. `docs/acc01-org-ux-r02-r05-d01-source-delta.json` — exact baseline archive.
2. `docs/13-development/acc01-org-ux-r02-r05-h01.md` — this blocked assessment.
3. `docs/13-development/acc01-org-ux-r02.md` — current blocked handoff link/status.
4. `docs/13-development/open-issues-and-validation.md` — fixture execution blocker.
5. `docs/acc01-org-source-delta.json` — blocked candidate inventory/status.

No application, domain, frontend, runtime, persistence, harness, test, migration
or credential-contract source is changed. Existing unrelated working-tree
changes are preserved. Source integrity means byte counts and SHA-256 checks
only; it does not validate live PostgreSQL state.

Frozen migration identities:

```text
acc01_003_organization_hierarchy.sql
d8c806ecb421fe877709e242ed689cb86efbab91e1e71a9a4d19ebe2afc44067
acc01_004_workspace_initial_administration.sql
4afb9f94420222ef43a3ffbb463119f0905f5707416b785d54809c98672325e0
acc01_005_principal_discovery.sql
dfdd012e1865268636c2f039c3db3ec811c1a91ddb44ead2bac0281812ce776d
```

## 7. Owner workflow while blocked

Source validation may be rerun independently using the established environment:

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$python = 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
foreach ($stage in @('SourceContracts','MemoryHTTP','Console')) {
    pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
        -OwnerRun -Stage $stage -Python $python
    if ($LASTEXITCODE -ne 0) { throw "Stop: $stage failed." }
}
Get-FileHash .\docs\acc01-org-source-delta.json -Algorithm SHA256
throw 'STOP: H01 is blocked on authorized rollback-only fixture execution. Do not run migration/parity/runtime stages.'
```

The source workflow does not approve Phase A/B. It must stop before
R02Upgrade/R02Parity/Runtime/DurableHTTP/Restart/Browser for this proposed H01
flow. No new migration or parity execution command can honestly be provided
until an authorized mechanism exists and the separated harness is implemented.
Do not run Fresh, All, reset, volume deletion or historical migration replay.

Recovery constraints:

- Owner-observed `acc01_004`: retain it while blocked; do not rerun the known-broken
  combined upgrade merely to discover the same trigger failure.
- If an independently authorized structural migration later commits `acc01_005`,
  never replay it—even after interruption or missing evidence. Require independent
  revision/object verification and a safe parity-only implementation first.
- Runtime/deployment validation requires successful PostgreSQL behavioral
  validation; durable HTTP/restart regressions then retain their own guarded
  target/checkpoint rules; Browser is still manual acceptance, not an automatic
  validation-stage implication.

No engineering acceptance, production readiness, ACC-01-IAM work or ACC-02 work
is started by this blocked documentation candidate.
