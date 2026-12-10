"""Incremental, isolated-only AUD-LEASE-001 correction; no row or sequence rewrites."""

from pathlib import Path

from alembic import context, op
from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

revision = "s063_001"
down_revision = "s06_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    try:
        authorized = context.config.attributes.get("audit_lease_validation") == "slice063-v1"
    except (NameError, AttributeError):
        authorized = False
    if not authorized:
        raise AuthorizationDenied("Audit lease migration requires reviewed isolated workflow")
    connection = op.get_bind()
    if (
        connection.execute(
            text("SELECT version_num FROM s02_migrations.alembic_version")
        ).scalar_one()
        != down_revision
    ):
        raise AuthorizationDenied("Audit lease predecessor mismatch")
    connection.execute(text(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")))


def downgrade() -> None:
    raise AuthorizationDenied("Unsafe audit lease downgrade disabled; forward recovery only")
