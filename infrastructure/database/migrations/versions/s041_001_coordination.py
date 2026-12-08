"""Proposed isolated coordination capabilities; requires explicit role provisioning."""

from pathlib import Path

from alembic import op
from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

revision = "s041_001"
down_revision = "s04_003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.get_bind().execute(text(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")))


def downgrade() -> None:
    raise AuthorizationDenied("Destructive coordination downgrade disabled")
