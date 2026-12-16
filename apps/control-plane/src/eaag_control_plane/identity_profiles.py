"""FP004-D01 selection boundary; target acquisition is explicit in the composition.

No dependency import, secret lookup, network access or permissive fallback occurs
here. No target availability can select a different profile implicitly.
"""

from dataclasses import dataclass
from enum import Enum

from eaag_domain.errors import AuthorizationDenied, InvalidValue


class PersistenceProfile(str, Enum):
    MEMORY = "memory"
    POSTGRESQL = "postgresql"


@dataclass(frozen=True)
class PostgreSQLTarget:
    """Non-secret proposed isolated target; never a DSN or credential container."""

    port: int
    host: str = "127.0.0.1"
    database: str = "eaag_fp004_controlled"
    role: str = "eaag_s03_identity"

    def __post_init__(self):
        if (
            type(self.port) is not int or not 1024 <= self.port <= 65535
            or self.port in {5173, 8765}
            or self.host != "127.0.0.1"
            or self.database != "eaag_fp004_controlled"
            or self.role != "eaag_s03_identity"
        ):
            raise InvalidValue("Invalid isolated FP-004 target configuration")


def require_profile(mode, profile, target=None):
    """Validate before constructing services/resources; return the selected enum."""
    if mode != "controlled-development":
        raise AuthorizationDenied("Controlled identity only")
    try:
        selected = PersistenceProfile(profile)
    except (ValueError, TypeError):
        raise InvalidValue("Unsupported controlled persistence profile") from None
    if selected is PersistenceProfile.MEMORY:
        if target is not None:
            raise InvalidValue("Memory profile does not accept database configuration")
        return selected
    if not isinstance(target, PostgreSQLTarget):
        raise InvalidValue("PostgreSQL requires an explicit isolated target")
    return selected
