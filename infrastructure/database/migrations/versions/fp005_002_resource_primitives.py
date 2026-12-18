"""FP005 S01 private resource primitives; activation is explicitly out of scope."""

import hashlib
from pathlib import Path

from alembic import context, op
from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

revision = "fp005_002"
down_revision = "fp005_001"
branch_labels = None
depends_on = None

SQL_SHA256 = "42b78296d18334b3e55da068ef793b4430dce700bc42ae02a898011f7d6d236b"


def upgrade():
    if context.config.attributes.get("fp005_resource_primitives") != "fp005-controlled-v1":
        raise AuthorizationDenied("Explicit FP005 resource migration authority required")
    connection = op.get_bind()
    row = connection.execute(text(
        "SELECT current_database(),shobj_description(oid,'pg_database'),"
        "current_setting('server_version_num')::integer "
        "FROM pg_database WHERE datname=current_database()"
    )).one()
    if tuple(row) != (
        "eaag_fp005_controlled", "eaag-fp005-controlled-synthetic-only-v1", 170007,
    ):
        raise AuthorizationDenied("Dedicated FP005 target required")
    revisions = connection.execute(text(
        "SELECT version_num FROM s02_migrations.alembic_version"
    )).scalars().all()
    if revisions != [down_revision]:
        raise AuthorizationDenied("FP005 migration predecessor mismatch")
    sql = Path(__file__).with_suffix(".sql").read_text("utf-8")
    if hashlib.sha256(sql.encode("utf-8")).hexdigest() != SQL_SHA256:
        raise AuthorizationDenied("FP005 resource SQL integrity mismatch")
    connection.exec_driver_sql(sql)


def downgrade():
    raise AuthorizationDenied("Forward recovery only")
