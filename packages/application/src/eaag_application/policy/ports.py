"""Product-owned PAP/PIP/PDP/PEP contracts; no concrete evaluator or infrastructure handles."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from eaag_domain.governance import Scope
from eaag_domain.identity import AuthenticatedIdentity
from eaag_domain.policy import (
    Decision,
    Evaluation,
    Facts,
    Invocation,
    Obligation,
    PolicyContext,
    PolicyInput,
    ResourceFacts,
)
from eaag_domain.values import PrincipalReference, ResourceReference

from eaag_application.governance.ports import CandidatePermissions


@dataclass(frozen=True)
class ManagementFacts:
    identity: AuthenticatedIdentity
    scope: Scope
    candidates: CandidatePermissions
    organization_active: bool
    workspace_active: bool
    memberships_active: bool


class ContextInformation(Protocol):
    def resolve(self, authentication: object, invocation: Invocation) -> PolicyContext: ...
    def revalidate(
        self, authentication: object, previous: PolicyContext, invocation: Invocation
    ) -> PolicyContext: ...


class PolicySource(Protocol):
    def select(self, references: tuple[ResourceReference, ...]) -> PolicyInput: ...


class ResourceInformation(Protocol):
    def resolve(self, invocation: Invocation) -> ResourceFacts: ...


class Evaluator(Protocol):
    def evaluate(
        self,
        revisions: PolicyInput,
        invocation: Invocation,
        principal: PrincipalReference,
        permissions: frozenset[str],
        facts: Facts,
    ) -> Evaluation: ...


class Enforcement(Protocol):
    def supports(self, obligations: tuple[Obligation, ...]) -> bool: ...
    def perform(
        self, invocation: Invocation, obligations: tuple[Obligation, ...]
    ) -> tuple[int, ...]: ...


class AuditIntent(Protocol):
    """Owned safe intent projection. Isolated adapters do not satisfy durable audit gates."""

    def record(
        self,
        decision: Decision,
        invocation: Invocation,
        principal: PrincipalReference | None,
        phase: str,
    ) -> bool: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class References(Protocol):
    def identifier(self) -> str: ...
