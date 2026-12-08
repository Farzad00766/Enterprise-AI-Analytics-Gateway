"""Synthetic exact approvals, never production policy or authoritative external state."""

from dataclasses import dataclass, field

from eaag_domain.governance import Scope
from eaag_domain.values import PrincipalReference

from eaag_application.governance.ports import MutationDecision, Transaction


@dataclass
class SyntheticAccessAuthority:
    decisions: dict[tuple[PrincipalReference, str, Scope, frozenset[str]], MutationDecision] = (
        field(default_factory=dict)
    )
    audit_available: bool = False

    def decide(
        self, actor: PrincipalReference, action: str, scope: Scope, permissions: frozenset[str]
    ) -> MutationDecision:
        return self.decisions.get((actor, action, scope, permissions), MutationDecision())

    def stage(self, tx: Transaction, action: str, actor: PrincipalReference) -> bool:
        if self.audit_available is not True:
            return False
        tx.evidence(action, actor)
        return True
