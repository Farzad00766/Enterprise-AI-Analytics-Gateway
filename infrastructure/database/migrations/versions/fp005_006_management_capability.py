"""Bounded coordinated management capability envelope; source-only, no activation."""

import hashlib
from pathlib import Path

from alembic import context, op
from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

revision = "fp005_006"
down_revision = "fp005_005"
branch_labels = None
depends_on = None
SQL_SHA256 = "f335a35063d33919edf53792f6375183e9add91fc7ae1908de07b00c089af7b7"


def upgrade():
    if context.config.attributes.get("fp005_management_capability") != "fp005-controlled-v1":
        raise AuthorizationDenied("Explicit FP005 management capability migration required")
    connection = op.get_bind()
    url = connection.engine.url
    if (
        url.drivername != "postgresql+psycopg" or url.host != "127.0.0.1"
        or url.port != 55485 or url.database != "eaag_fp005_controlled"
        or url.username != "fp005_provisioner" or url.query
    ):
        raise AuthorizationDenied("Dedicated FP005 migration endpoint required")
    row = connection.execute(text(
        "SELECT current_database(),session_user,current_user,"
        "shobj_description(oid,'pg_database'),current_setting('server_version_num')::integer "
        "FROM pg_database WHERE datname=current_database()"
    )).one()
    if tuple(row) != (
        "eaag_fp005_controlled", "fp005_provisioner", "fp005_provisioner",
        "eaag-fp005-controlled-synthetic-only-v1", 170007,
    ):
        raise AuthorizationDenied("Dedicated FP005 target required")
    if connection.execute(text(
        "SELECT version_num FROM s02_migrations.alembic_version"
    )).scalars().all() != [down_revision]:
        raise AuthorizationDenied("FP005 migration predecessor mismatch")
    sql = Path(__file__).with_suffix(".sql").read_text("utf-8")
    if hashlib.sha256(sql.encode("utf-8")).hexdigest() != SQL_SHA256:
        raise AuthorizationDenied("FP005 capability SQL integrity mismatch")
    connection.exec_driver_sql(sql)


def downgrade():
    raise AuthorizationDenied("Forward recovery only")
