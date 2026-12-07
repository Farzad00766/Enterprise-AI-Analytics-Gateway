# Python Standards

Status: draft engineering specification; no production implementation exists.

## Package and type boundaries

Use valid `eaag_<name>` package names under src layout when implementation begins; hyphenated repository directories are not import names. Domain uses explicit typed value objects and no ORM/FastAPI/engine/provider imports. Application ports describe side effects; adapters map Pydantic/SQLAlchemy/driver types at boundaries.

Use typed parameters/returns, explicit UTC/time/decimal semantics, immutable revision inputs and sanitized exceptions. Prefer dependency injection over global clients. Test cancellation, pooled session reset and transaction rollback. Ruff/Mypy/Pytest configuration and supported runtime matrix require initial tooling review rather than invented clean checks.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
