"""Narrow Audit Management-owned append-only durable intent and bounded outbox delivery state."""

from pathlib import Path

from alembic import context, op
from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

revision = "s06_001"
down_revision = "s051_001"
branch_labels = None
depends_on = None

# Slice06.1 found incomplete runtime capabilities and an unsafe integration cleanup path.
# This unapplied candidate must not be executed merely because structural checks pass.
AUDIT_CANDIDATE_REVIEW_COMPLETE = False


def upgrade() -> None:
    try:
        validation = context.config.attributes.get("audit_candidate_validation") == "slice062-v1"
    except (NameError, AttributeError):
        validation = False
    if not AUDIT_CANDIDATE_REVIEW_COMPLETE and not validation:
        raise AuthorizationDenied(
            "Audit migration blocked pending Slice06.1 persistence acceptance"
        )
    op.get_bind().execute(text(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")))


def downgrade() -> None:
    raise AuthorizationDenied("Audit durability downgrade disabled")
