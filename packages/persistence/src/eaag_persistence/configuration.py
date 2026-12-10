"""Strict loopback/test-marker configuration, not a production connection provider."""

from dataclasses import dataclass, field

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import SQLAlchemyError

MARKER = "eaag-slice02-disposable-synthetic-only-v1"
DATABASE = "eaag_slice02_test"
ROLES = frozenset(
    {
        "eaag_s02_runtime",
        "eaag_s02_platform",
        "eaag_s02_migrator",
        "eaag_s03_identity",
        "eaag_s04_access",
        "eaag_s041_coordination",
        "eaag_s051_context",
        "eaag_s06_audit",
        "eaag_s06_read",
        "eaag_s06_dispatch",
    }
)


@dataclass(frozen=True)
class TestDatabase:
    url: str = field(repr=False)
    opt_in: str = ""
    pool_size: int = 1
    pool_timeout: int = 5
    connect_timeout: int = 5
    sql_logging: bool = False

    def parsed(self) -> URL:
        try:
            url = make_url(self.url)
        except Exception:
            raise InvalidValue("Invalid isolated database configuration") from None
        if self.opt_in != MARKER:
            raise AuthorizationDenied("Explicit disposable test database opt-in is required")
        if (
            url.drivername != "postgresql+psycopg"
            or url.host not in {"127.0.0.1", "localhost"}
            or url.database != DATABASE
            or url.username not in ROLES
            or url.query
        ):
            raise AuthorizationDenied("Database target is not an allowed isolated test target")
        if not 1 <= self.pool_size <= 4 or min(self.pool_timeout, self.connect_timeout) < 1:
            raise InvalidValue("Invalid bounded test pool configuration")
        if self.sql_logging:
            raise AuthorizationDenied("SQL logging is disabled to avoid parameter disclosure")
        return url

    def engine(self) -> Engine:
        return create_engine(
            self.parsed(),
            pool_size=self.pool_size,
            max_overflow=0,
            pool_timeout=self.pool_timeout,
            pool_reset_on_return="rollback",
            connect_args={"connect_timeout": self.connect_timeout},
            hide_parameters=True,
            echo=False,
        )


def verify_target(engine: Engine, expected_role: str) -> None:
    """Must run before any adapter mutation; marker is provisioned out of band."""
    try:
        with engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT current_database(), session_user, current_user, "
                    "shobj_description(oid, 'pg_database') "
                    "FROM pg_database WHERE datname=current_database()"
                )
            ).one()
            if tuple(row) != (DATABASE, expected_role, expected_role, MARKER):
                raise AuthorizationDenied("Database test identity could not be established")
            if expected_role != "eaag_s02_migrator":
                unsafe = connection.execute(
                    text(
                        "SELECT rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb "
                        "FROM pg_roles WHERE rolname=current_user"
                    )
                ).scalar_one()
                member = connection.execute(
                    text(
                        "SELECT EXISTS (SELECT 1 FROM pg_auth_members m JOIN pg_roles r "
                        "ON r.oid=m.member WHERE r.rolname=current_user)"
                    )
                ).scalar_one()
                owns = connection.execute(
                    text(
                        "SELECT EXISTS (SELECT 1 FROM pg_class c JOIN pg_roles r "
                        "ON r.oid=c.relowner WHERE r.rolname=current_user "
                        "AND c.relnamespace IN (SELECT oid FROM pg_namespace "
                        "WHERE nspname IN ('organization','identity','audit','s06_test')))"
                    )
                ).scalar_one()
                if unsafe or member or owns:
                    raise AuthorizationDenied("Unsafe isolated runtime database role")
    except SQLAlchemyError:
        raise DependencyUnavailable("Isolated database verification failed") from None
