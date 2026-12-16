# FP-004 Owner startup — controlled profiles only

Prerequisites: repository root PowerShell, approved `.venv-fp002` (Memory),
`.venv-fp004` (SQL runtime), `.venv-validation` (verified provisioning harness),
existing reviewed Node toolchain. Do not reinstall merely to start. Brand NEXUS,
Gate A BLOCKED; Production DISABLED.

Current observation: SQL container running at `127.0.0.1:55484`; task validation
HTTP processes on 8766/8767 have stopped. Existing Owner listeners on 8765
(PID 23668) and 5173 (PID 32296) were not stopped or replaced. Port presence is
not proof that those old processes loaded current source.

## Memory

First verify port 8765 is free, or stop only your positively identified foreground
backend using its terminal Ctrl+C. Do not terminate an unknown listener.

```powershell
Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue
.\scripts\fp004-runtime.ps1 -PersistenceProfile memory -Bootstrap
```

Interactive bootstrap: choose synthetic lowercase PrincipalId/display name and
15+ character password twice; never pass password as argv. Memory requires a new
explicit bootstrap after restart; state is nonpersistent.

In another terminal, only if the existing Owner Vite is not already in use:

```powershell
.\scripts\fp003-node.ps1 -Task dev
```

Login URL: `http://127.0.0.1:5173/login`. Use the synthetic identity you supplied.
Shutdown owned foreground backend/frontend using Ctrl+C.

## PostgreSQL

Existing container `eaag-fp004-postgres`, persistent volume
`eaag-fp004-postgres-data`, cluster `7719777560986583084`; PostgreSQL 17.7,
database `eaag_fp004_controlled`, final migration `fp004_002`.
Never recreate/reset/migrate/bootstrap merely to start the existing installation.

```powershell
# Verifies ownership/volume/image before restarting only the owned resource.
# Needed only when the dedicated container is stopped:
.\scripts\fp004-postgresql-owner-validation.ps1 -Stage Restart
.\scripts\fp004-postgresql-owner-validation.ps1 -Stage Preflight
# Requires port 8765 free; do not kill an unidentified existing listener.
.\scripts\fp004-runtime.ps1 -PersistenceProfile postgresql -UseVerifiedTarget
```

Start/reuse frontend as above; same `/login` URL and same frontend flow.
Use an existing synthetic account with its originally supplied password.
Validation-created passwords were deliberately not printed; no default credential
is provided. If you did not choose/retain a synthetic credential, do not reset or
repeat bootstrap: request an explicit controlled account provisioning procedure.
Private external task files are resolved internally, never print their contents.

Shutdown backend Ctrl+C, then optionally:

```powershell
.\scripts\fp004-postgresql-owner-validation.ps1 -Stage Stop
```

This preserves the volume. No `down -v`, prune, TRUNCATE, reset or historical
container operation. `Contracts`/`HttpDurability` are validation, not normal startup.
