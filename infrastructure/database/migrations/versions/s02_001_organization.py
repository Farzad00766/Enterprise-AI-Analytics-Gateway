"""Reviewed isolated-test schema candidate, not a production-approved migration."""

import hashlib
from pathlib import Path

from alembic import op
from eaag_domain.errors import AuthorizationDenied

revision = "s02_001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
    expected = "36abd286fe6f38416c34d0d035c75b7e8a03551bbaded4ea2e27f87e28c35c74"
    if hashlib.sha256(sql.encode()).hexdigest() != expected:
        raise AuthorizationDenied("Frozen migration SQL integrity check failed")
    op.get_bind().exec_driver_sql(sql)


def downgrade() -> None:
    # Intentionally no destructive rollback path, even for test data. Disposal is
    # a separate opt-in container operation, not a silent schema downgrade.
    raise AuthorizationDenied("Destructive downgrade disabled; dispose the verified test container")
