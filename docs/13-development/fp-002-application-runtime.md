# EAAG-FP-002 — Application Runtime

Status is implemented pending Owner acceptance. The transport-independent implementation is available in the [control-plane runtime module](../../apps/control-plane/src/eaag_control_plane/runtime.py). The owning context is Control Plane composition. Domain ownership stays with Organization/Workspace, Identity, Governance, Audit and Secrets. Trace P1-002/009/010/011/012/014/015, FR-PHASEONE and AC-PHASEONE-004/005 through the [Phase 1 contracts](../06-contracts/platform-foundation.md) and [readiness gates](readiness-gates.md).

## Runtime deliverable

Deliver a real, extensible application runtime foundation with a maintained host entrypoint, configuration, lifecycle and health/readiness. Provide composition boundaries for future integration of identity, management APIs, governance and the frontend. Isolated test hosts can inform and verify the runtime. Initial execution is limited to explicitly authorized controlled-development modes. Protected effects and production remain subject to their existing gates.

## Existing code and boundaries

- [Control plane](../../apps/control-plane/README.md) provides explicit isolated composition and isolated PostgreSQL, identity, policy, context, coordination, access and audit test hosts. The [isolated composition module](../../apps/control-plane/src/eaag_control_plane/isolated.py) wires non-networked application ports. Host boundaries prohibit cross-context table access and inline analytical execution.
- Reuse the existing [application ports](../../packages/application/src/eaag_application), [testing adapters](../../packages/application/src/eaag_application/testing), [persistence adapters](../../packages/persistence/src/eaag_persistence) and established [control-plane trust boundary](../03-architecture/control-plane.md). Existing PostgreSQL test hosts are evidence and references. Runtime composition must have an explicit authorized mode.
- TS-001 may run within FP-002 to resolve host framework, dependency/version compatibility and lifecycle mechanics. Record the result in the package review and obtain separate approval only for an unresolved material decision or protected operation that requires it. Dependency selection and installation require explicit authorization. Review [dependency rules](dependency-rules.md), ADR-020/022/026/027 and relevant [identity](../05-subsystems/identity-management.md), [policy](../05-subsystems/policy-engine.md) and [audit](../05-subsystems/audit-and-observability.md) specifications.

## Execution sequence and acceptance

1. Specify a reviewed configuration schema for explicit authorized mode, local bind, timeouts and test-adapter injection. Validate on startup and reject unknown or production modes before creating resources. Errors and health responses expose no credentials, source names or tenant facts.
2. Place composition in the host. Own startup, resource initialization, graceful stop, cancellation and cleanup there. Imports do not start services, connect to databases or apply migrations.
3. Define liveness as process availability and readiness as availability of the dependencies required by the active **authorized** mode. If a mandatory dependency is unavailable, readiness fails and related operations remain closed. Define stable, sanitized status/error DTOs, correlation and health exposure policy with FP-003.
4. For a separately authorized controlled demonstration, use a loopback host with synthetic/in-memory ports, deny-by-default policy and no real fixture, protected credential or external operational effects. Starting a server or executing integration tests requires the package's execution authorization. Real identity/bootstrap, protected REST, persistent state, secrets and mandatory audit remain subject to Gate A, VAL-006/013/016/017 and the applicable isolated validation profile.
5. Validate config rejection, import without side effects, host start/stop, dependency outage, accurate health/readiness, sanitized output, scoped denial and dependency boundaries. Show that prohibited modes never open external connections or expose protected routes. Record commands and omitted checks.

Non-goals include production composition, database migrations, live fixtures, mandatory OIDC, provider or connector integration, and implementing later identity/management endpoints. The shell-independent runtime, health-only development profile and configuration/lifecycle tests may proceed without FP-003. Integration needs agreed versioned endpoint, error, health/readiness, correlation and scope/session contracts. [Frontend handoff](fp-003-frontend-foundation.md)

## TS-001-D01 technology decision

**OWNER_APPROVED.** The Product Owner approved Python 3.12, FastAPI 0.168.0, Uvicorn 0.57.0, ASGI lifespan, asyncio and h11 HTTP/1.1 for controlled FP-002 development. The approval includes reviewed offline installation into the dedicated environment. ADR-026/027 govern the architecture. Framework imports are confined to the HTTP adapter and Uvicorn entrypoint.

The [scoped VAL-001/002 dependency review](fp-002-dependency-review.md) records the exact wheel set, license and provenance evidence, current advisory lookup and successful hash-verified offline installation. The existing validation environments retain their own dependencies. VAL-001/002 remain open for the broader production and release scopes.

## Implemented runtime

The host-facing entrypoint is `ApplicationRuntime(RuntimeConfig(...), dependencies=...)` from `eaag_control_plane.runtime`. An explicit mode and numeric loopback address are validated before dependency initialization. Managed dependencies are async context managers with readiness probes. Startup and readiness enforce time budgets. Acquired resources unwind in reverse order on shutdown or failure, readiness falls before cleanup, and startup/cleanup errors expose fixed messages. An empty controlled-development profile reports readiness for its own lifecycle only.

Organization, Workspace, Identity and sessions, Governance and Policy, Audit, and Secret Broker keep their existing application-port owners. FP-002 exposes lifecycle and readiness composition for that future wiring. Subsequent management packages must establish authoritative session and tenant context, policy, and required audit at their entry and effect boundaries. The controlled HTTP composition uses an empty dependency set and initializes none of these protected ports.

## Versioned HTTP contract and FP-003 handoff

The API base is /api/v1. The two health routes accept bodyless GET and return JSON with a single required string property, status. Development clients use the numeric loopback URL and a same-origin frontend adapter or a separately reviewed local development proxy.

| Route | Success body and status | Unavailable body and status |
|---|---|---|
| `GET /api/v1/health/live` | `200 {"status":"alive"}` | `503 {"status":"unavailable"}` when the handler can respond outside its live phase |
| `GET /api/v1/health/ready` | `200 {"status":"ready"}` | `503 {"status":"not_ready"}` when startup or required probes prevent readiness, or shutdown has begun |

An application response supplies a newly generated lowercase UUIDv4 in `X-Request-ID`. A client can retain that header for support. The server does not reflect an incoming identifier or use correlation as identity or workspace scope. Application-generated routing, timeout and server errors use an object with an `error` member containing string `code` and fixed string `message`. A 404 body is `{"error":{"code":"not_found","message":"Resource not found."}}`. Connection overload and protocol-level failures handled by Uvicorn or h11 may produce a response before the application can emit JSON or correlation. The frontend must handle transport errors alongside versioned API errors. Health and error bodies carry no dependency names or exception details. Future identity/session and workspace contracts use separate governed endpoints under the versioned API.


## Runtime review resolutions

- RT-001. The runtime drops readiness before cleanup, applies a shutdown grace deadline to cooperative managed dependencies, requests cancellation on expiry and rejects restart while cleanup is pending. Uvicorn applies a separate graceful-shutdown budget to server work. Future dependencies must avoid blocking the event loop and cooperate with cancellation.
- RT-002. The transport requires a loopback peer and loopback Host matching the configured authority. Its body budget is zero, concurrency defaults to 16 application requests and the application deadline defaults to five seconds from ASGI admission. Exceeding these bounds yields 413, 503 or 504. Uvicorn adds a dispatch concurrency backstop, a 16 KiB incomplete-event limit and a bounded keep-alive. The application deadline starts after the server parses headers.
- RT-003. Tests cover a stalled startup after an earlier dependency was acquired, cleanup after initialization failure and cancellation, and a stalled shutdown. Actual loopback tests exercise health, dependency-unavailable readiness, route/body/Host denials, busy and timeout responses, error sanitization and UUIDv4 correlation. [PowerShell instructions](../../apps/control-plane/README.md#fp-002-controlled-development)
