"""Product-owned PAP/PIP/PDP/PEP contracts; no concrete evaluator or infrastructure handles."""

from datetime import datetime
from typing import Protocol

from eaag_domain.context import ResolvedTenantContext
from eaag_domain.policy import (
    Decision,
    Evaluation,
    Facts,
    Invocation,
    Obligation,
    PolicyInput,
    ResourceFacts,
)
from eaag_domain.values import PrincipalReference, ResourceReference


class ContextInformation(Protocol):
    def resolve(self, authentication: object, invocation: Invocation) -> ResolvedTenantContext: ...
    def revalidate(
        self, authentication: object, previous: ResolvedTenantContext, invocation: Invocation
    ) -> ResolvedTenantContext: ...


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
