"""Closed Owner-operated P01 enrollment/admission runtime entry points.

The caller supplies the already-verified `eaag_fp005_operator` connection factory
and configured operator principal; no credentials/engines are created here.
Every call is audited with a canonical v1alpha1 digest and has no bootstrap,
HTTP or directory authority.
"""
from eaag_domain.audit import (
    ActorResolution, AuditEvent, AuditResource, EventType, Outcome, compute_digest,
)
from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import PrincipalReference, PrincipalType, OrganizationId, identifier
from sqlalchemy import text


class IamP01OperatorProvisioner:
    def __init__(self, connection_factory, operator, tokens, clock):
        if not callable(connection_factory):
            raise InvalidValue("Explicit operator connection factory required")
        if not isinstance(operator, PrincipalReference) or operator.principal_type is not PrincipalType.HUMAN_USER:
            raise InvalidValue("Configured human operator principal required")
        self.connection_factory, self.operator = connection_factory, operator
        self.tokens, self.clock = tokens, clock

    def _event(self, event_id, now, action, event_type, resource, scope):
        event = AuditEvent(
            event_id, event_type, now, scope, action, Outcome.SUCCEEDED, "iam-p01",
            event_id, event_id, "internal", ActorResolution.AUTHENTICATED,
            principal=self.operator, resource=AuditResource(resource, "principal"),
        )
        return event, compute_digest(event)

    def enroll_platform(self, subject, assignment_id):
        if not isinstance(subject, PrincipalReference) or subject.principal_type is not PrincipalType.HUMAN_USER:
            raise InvalidValue("Human subject principal required")
        identifier(assignment_id)
        if subject == self.operator:
            raise AuthorizationDenied("Self-enrollment is forbidden")
        event_id, now = self.tokens.identifier(), self.clock.now()
        _, digest = self._event(
            event_id, now, "identity.management.enroll", EventType.ROLE_ASSIGNMENT,
            subject.principal_id, Scope("platform"),
        )
        with self.connection_factory() as connection:
            with connection.begin():
                connection.execute(text(
                    "SELECT governance.iam_p01_enroll_platform(:operator,:subject,:assignment,:event,:occurred,:digest)"
                ), {"operator": self.operator.principal_id, "subject": subject.principal_id,
                    "assignment": assignment_id, "event": event_id, "occurred": now,
                    "digest": digest})
        return {"assignmentId": assignment_id, "subjectId": subject.principal_id, "outcome": "committed"}

    def admit_organization_subject(self, actor, organization_id, subject):
        if (
            not isinstance(actor, PrincipalReference) or not isinstance(subject, PrincipalReference)
            or not isinstance(organization_id, OrganizationId)
            or actor.principal_type is not PrincipalType.HUMAN_USER
            or subject.principal_type is not PrincipalType.HUMAN_USER
            or actor in {self.operator, subject} or subject == self.operator
        ):
            raise AuthorizationDenied("Distinct operator, actor and subject required")
        event_id, now = self.tokens.identifier(), self.clock.now()
        scope = Scope("organization", organization_id)
        _, digest = self._event(
            event_id, now, "identity.subject.admit", EventType.PRINCIPAL_CHANGE,
            subject.principal_id, scope,
        )
        with self.connection_factory() as connection:
            with connection.begin():
                connection.execute(text(
                    "SELECT governance.iam_p01_admit_subject(:operator,:actor,:org,:subject,:event,:occurred,:digest)"
                ), {"operator": self.operator.principal_id, "actor": actor.principal_id,
                    "org": organization_id.value, "subject": subject.principal_id,
                    "event": event_id, "occurred": now, "digest": digest})
        return {"scope": {"type": "organization", "organizationId": organization_id.value},
                "subjectId": subject.principal_id, "outcome": "committed"}
