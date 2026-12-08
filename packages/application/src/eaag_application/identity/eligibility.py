"""Identity-owned minimal read projection. No credential or display-name disclosure."""

from dataclasses import dataclass
from typing import Protocol

from eaag_domain.identity import AccountStatus
from eaag_domain.values import ConcurrencyVersion, PrincipalReference


@dataclass(frozen=True)
class PrincipalEligibility:
    principal: PrincipalReference
    status: AccountStatus
    version: ConcurrencyVersion

    @property
    def active(self) -> bool:
        return self.status is AccountStatus.ACTIVE


class IdentityEligibilityReader(Protocol):
    def principal_eligibility(
        self, principal: PrincipalReference
    ) -> PrincipalEligibility | None: ...
