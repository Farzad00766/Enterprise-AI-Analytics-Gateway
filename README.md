# Enterprise AI Analytics Gateway

Independent, on-premise-first infrastructure for governed enterprise analytics. Oracle AI, BI platforms and external agents are optional consumers, not core dependencies.

**Status: engineering foundation only.** No backend, UI, connector, authentication service, runtime or deployment is implemented. Schemas and interfaces are draft specifications; this repository cannot yet run the product.

## Start here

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
