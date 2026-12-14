# EAAG-FP-002 — Application Runtime

Status is prepared for review. Requires separate package authorization and an accepted FP-001 planning baseline. The owning context is Control Plane composition. Domain ownership stays with Organization/Workspace, Identity, Governance, Audit and Secrets. Trace P1-002/009/010/011/012/014/015, FR-PHASEONE and AC-PHASEONE-004/005 through the [Phase 1 contracts](../06-contracts/platform-foundation.md) and [readiness gates](readiness-gates.md).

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
