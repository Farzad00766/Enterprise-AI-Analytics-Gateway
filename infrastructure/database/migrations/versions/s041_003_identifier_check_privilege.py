"""Forward-only repair: capability owner must execute the existing Identity CHECK helper."""

from alembic import op
from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

revision = "s041_003"
down_revision = "s041_002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Principal UPDATE and session revocation re-evaluate existing identifier CHECKs.
    # No runtime/table/credential privileges, trigger changes or RLS bypass are needed.
    op.get_bind().execute(
        text(
            "GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) "
            "TO eaag_s041_identity_cap"
        )
    )


def downgrade() -> None:
    raise AuthorizationDenied("Removing a required security-capability dependency is disabled")
