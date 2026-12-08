"""Map candidate catalogue IDs to existing concrete OpenAPI actions, no wildcard aliases."""

from alembic import op
from eaag_domain.errors import AuthorizationDenied
from sqlalchemy import text

revision = "s04_002"
down_revision = "s04_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for identifier, action in (
        ("membership.manage", "membership.edit"),
        ("role.manage", "role.edit"),
        ("workspace.manage", "workspace.edit"),
    ):
        op.get_bind().execute(
            text("UPDATE governance.permissions SET action=:action WHERE permission_id=:id"),
            {"action": action, "id": identifier},
        )


def downgrade() -> None:
    raise AuthorizationDenied("Destructive/semantic rollback disabled")
