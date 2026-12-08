"""Explicit adapter test composition; no complete protected command is exposed."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sqlalchemy import Engine

from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.configuration import TestDatabase, verify_target
from eaag_persistence.unit_of_work import PostgresUnitOfWorkFactory


@dataclass(frozen=True)
class PostgresTestComposition:
    units: PostgresUnitOfWorkFactory
    engine: Engine

    def close(self) -> None:
        self.engine.dispose()


def compose_postgresql_test(*, mode: str, database: TestDatabase) -> PostgresTestComposition:
    if mode != "isolated-postgresql-test":
        raise AuthorizationDenied("Only isolated PostgreSQL adapter tests are supported")
    if database.parsed().username != "eaag_s02_runtime":
        raise AuthorizationDenied("Composition requires the restricted runtime role")
    engine = database.engine()
    try:
        verify_target(engine, "eaag_s02_runtime")
    except BaseException:
        engine.dispose()
        raise
    return PostgresTestComposition(PostgresUnitOfWorkFactory(engine), engine)
