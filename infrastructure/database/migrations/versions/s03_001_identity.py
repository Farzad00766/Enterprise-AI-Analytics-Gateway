"""Identity candidate. Synthetic grant/audit tables are provisioned separately."""

import hashlib
from pathlib import Path

from alembic import op
from eaag_domain.errors import AuthorizationDenied

revision = "s03_001"
down_revision = "s02_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
    if (
        hashlib.sha256(sql.encode()).hexdigest()
        != "44a1233ce7ef2b32d8e2ef3263c6920e9a2ec2fc91f34c823bd1b6a8e34bec0e"
    ):
        raise AuthorizationDenied("Frozen identity migration integrity check failed")
    op.get_bind().exec_driver_sql(sql)


def downgrade() -> None:
    raise AuthorizationDenied("Destructive identity downgrade disabled")
