# Enterprise AI Analytics Gateway

> **Product brand: ORACLE NEXUS** (short **NEXUS**). The heading above is the
> retained descriptive designation. `EAAG` remains the internal engineering
> identifier during transition; see [BRAND-001](docs/13-development/product-roadmap-decisions.md#brand-001--approved--oracle-nexus-product-naming).

Independent, on-premise-first infrastructure for governed enterprise analytics. Oracle AI, BI platforms and external agents are optional consumers, not core dependencies.

**Current engineering acceptance.** Slice 07.2, through Slice 07.2.7
Candidate02, has bounded Architecture Owner acceptance. Repository publication
is pending. Gate A remains Blocked and Production Runtime remains Disabled.
[Acceptance record](docs/13-development/slice-07-2-final-engineering-acceptance.md) ·
[Publication readiness](docs/13-development/slice-07-2-publication-readiness.md)

**Status: engineering foundation plus isolated implementation slices.** Organization/Workspace
domain code and synthetic application tests exist (Slice 01). Slice 02 adds candidate PostgreSQL
adapters, migration/RLS definitions and opt-in integration tests; all 31 database tests passed
in the user-run PostgreSQL 17.7 environment. No protected API, authentication service, UI, connector, analytical runtime or
production deployment is enabled. This repository cannot yet run the product.

- [Slice 01 report](docs/13-development/phase-01-slice-01-report.md)
- [Slice 02 report](docs/13-development/phase-01-slice-02-report.md)
- [Run disposable PostgreSQL tests](infrastructure/database/testing/README.md)

## Start here

Slice 04.1 coordinated transaction candidate: [report](docs/13-development/phase-01-slice-04-1-report.md)
and [user execution handoff](docs/13-development/slice-04-1-execution-handoff.md).
New PostgreSQL migrations/atomicity remain unverified until the handoff is executed.

Slice 04 adds isolated Membership/scoped RBAC candidates, not final authorization.
See [report and reproduction](docs/13-development/phase-01-slice-04-report.md).

Slice 03 now adds isolated Identity/local-authentication/session/bootstrap/recovery
validation, not production authentication. See the [Slice 03 report](docs/13-development/phase-01-slice-03-report.md)
and [test instructions/security limits](docs/08-security/isolated-identity-slice03.md).

- [Documentation index](docs/documentation-index.md)
- [Architecture](docs/03-architecture/architecture-overview.md) and [ADRs](docs/adr/index.md)
- [Balanced MVP scope](docs/12-mvp/mvp-scope.md) and [acceptance scenario](docs/12-mvp/mvp-acceptance-criteria.md)
- [Dependency-ordered roadmap](docs/13-development/development-roadmap.md)
- [Open issues and technology validation](docs/13-development/open-issues-and-validation.md)
- [Initialization report](docs/initialization-report.md)
- [Phase 0.1 hardening report](docs/13-development/architecture-hardening-report.md) and [phase-specific readiness](docs/13-development/readiness-gates.md)

## Validate the foundation

```powershell
.\.venv-validation\Scripts\python.exe scripts/validate_foundation.py --require-jsonschema --require-openapi
```

Create the isolated pinned development-only environment using [contributing](CONTRIBUTING.md); POSIX uses `.venv-validation/bin/python`. This validates schemas, examples, YAML/OpenAPI and documentation, not product behavior. Current results are separate from historical initialization evidence. No production dependencies are installed or locked yet. Existing images in `resources/` are user-owned reference material, not licensed sample data or releasable product assets.

## Product boundary

Read authorized sources, compute analytics, publish governed results/tools/events. Never mutate external operational records or provide arbitrary workflows, shell execution or HTTP tools. Writes to authorized internal analytical storage are permitted. Every data read, export, AI exposure and materialization is separately governed.

## Repository policy

No automated commit or push. Review the foundation before production implementation. No project license has been selected; do not infer open-source or redistribution permission from the repository's existence.
