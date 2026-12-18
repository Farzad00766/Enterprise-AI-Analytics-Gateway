"""Forward-only FP005 workspace suspension constraint, on a dedicated new target only."""

from pathlib import Path

from alembic import context, op
from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

revision = "fp005_001"
down_revision = "fp005_000"
branch_labels = None
depends_on = None


def upgrade():
    if context.config.attributes.get("fp005_workspace_lifecycle") != "fp005-controlled-v1":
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
        raise AuthorizationDenied("Dedicated positively verified FP005 target required")
    revisions = connection.execute(text(
        "SELECT version_num FROM s02_migrations.alembic_version"
    )).scalars().all()
    if revisions != [down_revision]:
        raise AuthorizationDenied("FP005 migration predecessor mismatch")
    connection.exec_driver_sql(Path(__file__).with_suffix(".sql").read_text("utf-8"))


def downgrade():
    raise AuthorizationDenied("Forward recovery only")
