"""Forward-only scalable platform Audit capacity evolution after fp005_007."""

import hashlib
from pathlib import Path

from alembic import context, op
from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

revision = "fp005_008"
down_revision = "fp005_007"
branch_labels = None
depends_on = None
SQL_SHA256 = "a2a0d3bbee44c8e5a20200d626be277722a8116a9281e2233b6fec0a1e0ef799"
RETAINED_CLUSTER = "7720300443366457382"


def upgrade():
    if context.config.attributes.get("fp005_platform_audit_capacity") != "fp005-controlled-v1":
        raise AuthorizationDenied("Explicit FP005 platform Audit capacity migration required")
    profile = context.config.attributes.get("fp005_target_profile", "retained-fp005-v1")
    connection = op.get_bind()
    url = connection.engine.url
    if profile == "retained-fp005-v1":
        expected_endpoint = ("127.0.0.1", 55485, "eaag_fp005_controlled", "fp005_provisioner")
        expected_database = (
            "eaag_fp005_controlled", "fp005_provisioner", "fp005_provisioner",
            "eaag-fp005-controlled-synthetic-only-v1", 170007,
        )
    elif profile == "final-fp005-v1":
        expected_endpoint = (
            "127.0.0.1", 55486, "eaag_fp005_final_controlled", "fp005_final_provisioner",
        )
        expected_database = (
            "eaag_fp005_final_controlled", "fp005_final_provisioner",
            "fp005_final_provisioner",
            "eaag-fp005-final-controlled-synthetic-only-v1", 170007,
        )
    else:
        raise AuthorizationDenied("Reviewed FP005 migration target profile required")
    if (
        url.drivername != "postgresql+psycopg" or url.query
        or (url.host, url.port, url.database, url.username) != expected_endpoint
    ):
        raise AuthorizationDenied("Dedicated FP005 migration endpoint required")
    row = connection.execute(text(
        "SELECT current_database(),session_user,current_user,"
        "shobj_description(oid,'pg_database'),current_setting('server_version_num')::integer "
        "FROM pg_database WHERE datname=current_database()"
    )).one()
    if tuple(row) != expected_database:
        raise AuthorizationDenied("Dedicated FP005 target required")
    if profile == "final-fp005-v1":
        cluster_id = connection.execute(text(
            "SELECT system_identifier::text FROM pg_control_system()"
        )).scalar_one()
        if not isinstance(cluster_id, str) or not cluster_id.isdigit() or (
            cluster_id == RETAINED_CLUSTER
        ):
            raise AuthorizationDenied("Independent FP005 final cluster identity required")
    if connection.execute(text(
        "SELECT version_num FROM s02_migrations.alembic_version"
    )).scalars().all() != [down_revision]:
        raise AuthorizationDenied("FP005 platform Audit capacity predecessor mismatch")
    sql = Path(__file__).with_suffix(".sql").read_text("utf-8")
    if hashlib.sha256(sql.encode("utf-8")).hexdigest() != SQL_SHA256:
        raise AuthorizationDenied("FP005 platform Audit capacity SQL integrity mismatch")
    connection.exec_driver_sql(sql)


def downgrade():
    raise AuthorizationDenied(
        "Forward recovery only; canonical platform Audit history and "
        "capacity state must not be deleted"
    )
