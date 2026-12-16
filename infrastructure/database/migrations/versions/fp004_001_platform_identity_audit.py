"""Forward-only canonical platform Identity Audit; dedicated FP-004 target only."""

from pathlib import Path

from alembic import context, op
from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

revision = "fp004_001"
down_revision = "s072_001"
branch_labels = None
depends_on = None


def upgrade():
    if context.config.attributes.get("fp004_platform_audit") != "fp004-controlled-v1":
        raise AuthorizationDenied("Explicit FP-004 migration authority required")
    connection = op.get_bind()
    row = connection.execute(text(
        "SELECT current_database(),shobj_description(oid,'pg_database') "
        "FROM pg_database WHERE datname=current_database()"
    )).one()
    if tuple(row) != (
        "eaag_fp004_controlled", "eaag-fp004-controlled-synthetic-only-v1",
    ):
        raise AuthorizationDenied("Dedicated FP-004 migration target required")
    if connection.execute(text(
        "SELECT version_num FROM s02_migrations.alembic_version"
    )).scalar_one() != down_revision:
        raise AuthorizationDenied("FP-004 migration predecessor mismatch")
    connection.exec_driver_sql(Path(__file__).with_suffix(".sql").read_text("utf-8"))


def downgrade():
    raise AuthorizationDenied("Forward recovery only; canonical Audit must not be deleted")
