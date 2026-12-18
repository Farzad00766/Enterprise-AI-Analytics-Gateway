"""FP005 isolated baseline applying canonical platform SQL under FP005 guard.

Accepted fp004_001/fp004_002 Python wrappers correctly require the FP004 marker;
they remain untouched. This branch verifies the new FP005 target and invokes
only those existing SQL bodies. It grants no management capability by itself.
"""

from pathlib import Path

from alembic import context, op
from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

revision = "fp005_000"
down_revision = "s072_001"
branch_labels = None
depends_on = None


def upgrade():
    if context.config.attributes.get("fp005_platform_baseline") != "fp005-controlled-v1":
        raise AuthorizationDenied("Explicit FP005 migration authority required")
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
        raise AuthorizationDenied("FP005 baseline predecessor mismatch")
    versions = Path(__file__).parent
    for name in (
        "fp004_001_platform_identity_audit.sql",
        "fp004_002_platform_outbox_integrity.sql",
    ):
        connection.exec_driver_sql((versions / name).read_text("utf-8"))


def downgrade():
    raise AuthorizationDenied("Forward recovery only")
