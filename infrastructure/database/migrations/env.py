"""Online migration only through a verified explicit test connection."""

from alembic import context
from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.configuration import DATABASE, MARKER
from sqlalchemy import Connection, text


def run() -> None:
    connection = context.config.attributes.get("connection")
    if not isinstance(connection, Connection) or context.is_offline_mode():
        raise AuthorizationDenied("Migrations require an explicit verified test connection")
    row = connection.execute(
        text(
            "SELECT current_database(), session_user, current_user, "
            "shobj_description(oid, 'pg_database') FROM pg_database "
            "WHERE datname=current_database()"
        )
    ).one()
    if tuple(row) != (DATABASE, "eaag_s02_migrator", "eaag_s02_migrator", MARKER):
        raise AuthorizationDenied("Migration database test identity is invalid")
    context.configure(
        connection=connection, transactional_ddl=True, version_table_schema="s02_migrations"
    )
    with context.begin_transaction():
        context.run_migrations()


run()
