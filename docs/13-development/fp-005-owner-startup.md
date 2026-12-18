# FP005 current controlled Memory startup

This is the implemented Memory increment only, **not** complete FP005 acceptance.
SQL startup is unavailable and intentionally fails closed. No Docker/migration
command is authorized by this guide.

From `E:\Enterprise AI Gateway`:

```powershell
$env:PYTHONPATH = (@(
  'apps/control-plane/src', 'packages/domain/src', 'packages/application/src',
  'packages/identity-adapters/src', 'packages/policy-engine/src', 'packages/persistence/src'
) | ForEach-Object { (Resolve-Path $_).Path }) -join ';'
.\.venv-fp004\Scripts\python.exe -B -m eaag_control_plane.organization_runtime `
  --mode controlled-development --persistence-profile memory `
  --bootstrap --initial-admin synthetic-owner --port 8765
```

In the interactive local terminal enter `synthetic-owner` as the bootstrap
PrincipalId, an explicit synthetic display name and a new 15+ character password.
Passwords are entered via getpass, not argv/environment/logs. The separate
`--initial-admin` argument explicitly selects an existing active subject to
approve for this process; bootstrap/login alone do not grant tenant authority.
This minimal launcher creates only the bootstrap account; a different selected
administrator must already exist through the owning Identity operator workflow.
There is no public account/membership provisioning endpoint.

In another terminal:

```powershell
.\scripts\fp003-node.ps1 -Task dev
```

Open `http://127.0.0.1:5173/login`, authenticate with the actual synthetic
credential, then open `/organizations`. Create an organization with the approved
administrator ID. The backend generates the organization/default IDs and commits
memberships/roles/Audit atomically. Use organization/workspace selectors; changing
selection never grants access or persists an authority token in browser storage.

Only the selected admin has explicit organization/default-workspace permissions.
Other newly created workspaces have **no inherited membership**, so they may not
appear in discovery until a separately authorized access workflow exists.
Name and typed settings editing plus suspend/reactivate are implemented in the
controlled Memory profile; PostgreSQL runtime remains unimplemented.

Stop only the processes you started using their terminal Ctrl+C. Memory data,
bootstrap/grants/sessions are process-local and lost on process restart; do not
mistake restarting with a new bootstrap for PostgreSQL durability validation.
No automatic migration, infrastructure creation or Memory fallback.
