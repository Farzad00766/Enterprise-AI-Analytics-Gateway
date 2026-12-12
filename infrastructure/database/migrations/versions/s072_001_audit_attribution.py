"""Incremental versioned dual-actor attribution, Workspace scope and protected admission."""

from pathlib import Path

from alembic import context, op
from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

revision = "s072_001"
down_revision = "s064_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    try:
        allowed = context.config.attributes.get("audit_attribution_validation") == "slice072-v1"
    except (NameError, AttributeError):
        allowed = False
    if not allowed:
        raise AuthorizationDenied("Audit attribution migration requires reviewed isolated workflow")
    connection = op.get_bind()
    if (
        connection.execute(
            text("SELECT version_num FROM s02_migrations.alembic_version")
        ).scalar_one()
        != down_revision
    ):
        raise AuthorizationDenied("Audit attribution predecessor mismatch")
    connection.execute(text(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")))


def downgrade() -> None:
    raise AuthorizationDenied("Unsafe audit attribution downgrade disabled; forward recovery only")
