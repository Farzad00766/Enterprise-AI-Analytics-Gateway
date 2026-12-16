# Control Plane

> User-facing product brand: **ORACLE NEXUS** (short **NEXUS**); EAAG remains the internal engineering identifier (BRAND-001).

## Purpose and responsibilities

Modular management API composition root and background-job host entry points. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: application ports, domain and infrastructure adapters. Forbidden: cross-context table access and inline analytical execution. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

src/eaag_control_plane/{api,modules,adapters}; separate background-worker entrypoint. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

FP004 formally Owner engineering accepted, pending Owner publication:
[formal record](../../docs/13-development/fp-004-owner-engineering-acceptance.md).
Startup remains unchanged; no source/migration/lock/runtime behavior changed
during acceptance registration.

Current dual-profile runtime: [Owner startup guide](../../docs/13-development/fp-004-owner-startup.md).
PostgreSQL is executable and validated at `fp004_002`; the earlier fail-closed
placeholder description below is historical. No default password or production mode.

FP004-D01: `scripts/fp004-runtime.ps1 -PersistenceProfile memory -Bootstrap`
explicitly selects the working process-local profile. Direct Python CLI now requires
`--persistence-profile`. `postgresql` is recognized but fails closed before any
resource acquisition: platform Audit and dedicated target capabilities are not
implemented. It is not a working persistent runtime.
[Reuse/blockers and handoff](../../docs/13-development/fp-004-dual-profile-assessment.md).

FP-004 adds a separate explicit controlled identity entrypoint while preserving
the FP-002 health host source. From a repository-root interactive PowerShell:

```powershell
.\scripts\fp004-runtime.ps1 -Bootstrap
```

Enter only a synthetic PrincipalId/display name and a securely prompted password;
never supply a password as a command argument. The account/session/audit state is
process-local and disappears on shutdown. Do not start the health-only host on the
same port simultaneously. [Scope, API, security and limitations](../../docs/13-development/fp-004-identity-session.md).
Stop this owned foreground process with Ctrl+C; do not terminate unrelated processes.

Slice 04.1 adds explicit `isolated-coordination-test` and `isolated-atomic-bootstrap-test`
composition. Both reject production before connecting. No endpoints/services are started;
new database atomicity/grants remain subject to user PostgreSQL execution.

Slice 03 adds only `identity_test.compose_identity_test(mode="isolated-identity-test", ...)`;
production mode rejects before connecting, security fakes deny by default, imports do not
start services/migrations. No login/bootstrap HTTP endpoints are provided.

Slice 01 provides only `eaag_control_plane.isolated.compose_isolated`, requiring explicit
`mode="isolated-test"`. Other modes reject; importing starts no server or service.
Production hosting and background jobs remain unimplemented.
See the [implementation report](../../docs/13-development/phase-01-slice-01-report.md).

## Specification and acceptance

### FP-002 controlled development

Use the [dedicated environment and offline installation instructions](../../docs/13-development/fp-002-dependency-review.md). In a foreground PowerShell session at the repository root, start the owned product entrypoint.

~~~powershell
$env:PYTHONPATH = (Resolve-Path 'apps/control-plane/src').Path
.\.venv-fp002\Scripts\python.exe -B -m eaag_control_plane --mode controlled-development --host 127.0.0.1 --port 8765
~~~

In another PowerShell terminal in the same operating environment, query both endpoints.

~~~powershell
Invoke-WebRequest -NoProxy -Uri 'http://127.0.0.1:8765/api/v1/health/live'
Invoke-WebRequest -NoProxy -Uri 'http://127.0.0.1:8765/api/v1/health/ready'
~~~

Press Ctrl+C once in the foreground server terminal and wait for application shutdown and the process to exit. The [FP-003 handoff](../../docs/13-development/fp-002-application-runtime.md#versioned-http-contract-and-fp-003-handoff) defines response bodies, errors and correlation. The controlled profile exposes health endpoints only.

Read [the relevant specification](../../docs/03-architecture/control-plane.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
