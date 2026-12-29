"""P01 PostgreSQL root over closed owning SQL participants.

No engine/credential acquisition, fallback, fixture injection or operational
effects on import. The verifier must positively admit the completed successor
profile. Missing SQL capabilities fail readiness; draft 006 is not usable yet.
"""

import json

from eaag_application.governance.ports import CandidatePermissions
from eaag_application.identity.directory import DirectoryPage, IdentitySummary
from eaag_application.identity.management import authority_action, scope_contract
from eaag_application.policy.ports import ManagementFacts
from eaag_domain.audit import ActorResolution, AuditEvent, AuditResource, Outcome, compute_digest
from eaag_domain.audit.iam import iam_event_type, validate_iam_event
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.identity import AccountStatus
from eaag_domain.organizations import MembershipStatus
from eaag_domain.policy import Effect, Evaluation
from eaag_domain.values import ConcurrencyVersion, PrincipalReference, PrincipalType, ResourceName
from sqlalchemy import text

from eaag_persistence.fp004_identity import CanonicalIdentityTransaction
from eaag_persistence.repositories import database_call


def _command_document(command):
    if command is None:
        return None
    fields = {
        "operationId": command.operation_id, "action": command.action,
        "scope": scope_contract(command.scope), "principalId": command.target,
        "expectedVersion": command.expected.value if command.expected else None,
        "displayName": command.display_name.value if command.display_name else None,
        "sessionId": command.session_id,
        "preferences": {
            "locale": command.preferences.locale, "timezone": command.preferences.timezone.value,
        } if command.preferences else None,
    }
    return {key: value for key, value in fields.items() if value is not None}


class PostgreSQLIdentityManagementStore:
    persistence_profile = "postgresql"

    def __init__(self, identity_service, evaluator, tokens, clock, *, engine, verifier):
        if not callable(getattr(verifier, "verify_iam_on", None)):
            raise InvalidValue("Explicit successor IAM target verifier required")
        if not callable(getattr(verifier, "require_iam_endpoint", None)):
            raise InvalidValue("Explicit restricted IAM execution endpoint required")
        verifier.require_iam_endpoint(engine.url)
        self.identity_service, self.evaluator = identity_service, evaluator
        self.tokens, self.clock = tokens, clock
        self.engine, self.verifier = engine, verifier

    def begin(self, authentication):
        return PostgreSQLIdentityManagementTransaction(self, authentication)

    def runtime_ready(self):
        try:
            with self.engine.connect() as connection:
                self.verifier.verify_iam_on(connection)
            return True
        except Exception:
            return False

    def close(self):
        self.engine.dispose()


class BorrowedIdentityParticipant(CanonicalIdentityTransaction):
    """Borrow the root; owns Identity/session rules, never commits independently."""

    def __init__(self, owner, connection):
        super().__init__(owner.identity_service.store)
        self.connection = connection
        self.finished = False

    def __exit__(self, *error):
        return None

    def commit_isolated(self):
        raise AuthorizationDenied("Only the IAM transaction root may commit")


class PostgreSQLIdentityManagementTransaction:
    def __init__(self, owner, authentication):
        self.owner, self.authentication = owner, authentication
        self.connection = None
        self.used = self.finished = False
        self.command = self.receipt = self.event = None
        self.selected = None

    def __enter__(self):
        if self.used:
            raise InvalidValue("Single-use IAM transaction required")
        self.used = True
        try:
            with self.owner.engine.connect() as probe:
                self.owner.verifier.verify_iam_on(probe)
            self.connection = self.owner.engine.connect().execution_options(isolation_level="SERIALIZABLE")
            self.connection.begin()
            self.run("SET LOCAL lock_timeout='5s'")
            self.run("SET LOCAL statement_timeout='30s'")
            self.run("SELECT pg_advisory_xact_lock(310016)")
            self.digest = self.owner.tokens.digest(self.authentication)
            row = self.run(
                "SELECT * FROM identity.iam_p01_authenticate(:digest)", {"digest": self.digest},
            ).mappings().one_or_none()
            if row is None:
                raise AuthorizationDenied("Authentication failed")
            from eaag_domain.identity import (
                AccountStatus, AuthenticatedIdentity, AuthenticationContext, IdentityPreferences,
                Principal,
            )
            from eaag_domain.values import (
                BusinessTimezone, ConcurrencyVersion, PrincipalReference, PrincipalType, ResourceName,
            )
            principal = Principal(
                PrincipalReference(row["actor_id"], PrincipalType.HUMAN_USER),
                ResourceName(row["display_name"]), AccountStatus(row["account_status"]),
                ConcurrencyVersion(row["account_version"]),
                IdentityPreferences(row["locale"], BusinessTimezone(row["business_timezone"])),
            )
            context = AuthenticationContext(
                row["session_issuer"], row["actor_id"], row["session_id"],
                row["authenticated_at"], row["expires_at"], ("password",), "single-factor",
            )
            self.identity = AuthenticatedIdentity(principal.reference, context)
            self.principal_record = principal
            self.now = self.owner.clock.now()
            self.request_id = self.owner.tokens.identifier()
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *error):
        if self.connection is not None:
            try:
                self.connection.rollback()
            finally:
                self.connection.close()
                self.connection = None

    def run(self, statement, values=None):
        if self.connection is None or self.finished or not self.connection.in_transaction():
            raise DependencyUnavailable("IAM root is not active")
        return database_call(lambda: self.connection.execute(text(statement), values or {}))

    def parameters(self, scope):
        return {
            "digest": self.digest,
            "org": scope.organization_id.value if scope.organization_id else None,
            "ws": scope.workspace_id.value if scope.workspace_id else None,
        }

    def decide(self, action, scope):
        value = self.run(
            "SELECT governance.iam_p01_facts(:digest,:org,:ws)", self.parameters(scope),
        ).scalar_one()
        if type(value) is not dict or set(value) != {
            "permissions", "memberships", "organizationActive", "workspaceActive", "membershipsActive",
        } or type(value["permissions"]) is not list or type(value["memberships"]) is not list:
            raise DependencyUnavailable("Invalid owning IAM facts")
        if (
            any(type(permission) is not str for permission in value["permissions"])
            or len(set(value["permissions"])) != len(value["permissions"])
            or any(type(version) is not int or version < 1 for version in value["memberships"])
        ):
            raise DependencyUnavailable("Invalid candidate permission or revision facts")
        if any(type(value[key]) is not bool for key in ("organizationActive", "workspaceActive", "membershipsActive")):
            raise DependencyUnavailable("Invalid lifecycle projection")
        candidates = CandidatePermissions(
            self.identity.principal, scope, frozenset(value["permissions"]), (), (),
            tuple(value["memberships"]), self.now,
        )
        facts = ManagementFacts(
            self.identity, scope, candidates, value["organizationActive"],
            value["workspaceActive"], value["membershipsActive"],
        )
        from eaag_application.context.service import ContextResolver
        try:
            ContextResolver.require_management_projection(facts, self.now, action)
        except AuthorizationDenied:
            return Evaluation(Effect.DENY, "no-scoped-permit")
        result = self.owner.evaluator.evaluate_management(facts, action, self.now)
        if result.effect is Effect.ALLOW and not result.obligations and result.composition is None:
            self.selected = (scope, action)
        return result

    def authorize(self, scope):
        decision = self.decide(authority_action("identity.list", scope), scope)
        if decision.effect is not Effect.ALLOW or decision.obligations or decision.composition is not None:
            self.deny(authority_action("identity.list", scope))
        return decision

    def visible_page(self, scope, query):
        decision = self.authorize(scope)
        if decision.effect is not Effect.ALLOW:
            raise AuthorizationDenied("IAM directory unavailable")
        value = self.run(
            "SELECT identity.iam_p01_directory(:digest,:org,CAST(:query AS jsonb))",
            {**self.parameters(scope), "query": json.dumps({
                "search": query.search, "identityStatus": query.identity_status.value if query.identity_status else None,
                "membershipStatus": query.membership_status.value if query.membership_status else None,
                "sort": query.sort, "descending": query.descending,
                "offset": query.offset, "limit": query.limit,
            })},
        ).scalar_one()
        items = tuple(IdentitySummary(
            PrincipalReference(row["principalId"], PrincipalType.HUMAN_USER),
            ResourceName(row["displayName"]), AccountStatus(row["identityStatus"]),
            ConcurrencyVersion(row["version"]),
            MembershipStatus(row["membershipStatus"]) if row["membershipStatus"] is not None else None,
            ConcurrencyVersion(row["membershipVersion"]) if row["membershipVersion"] is not None else None,
        ) for row in value["items"])
        page = DirectoryPage(scope, items, value["total"], query.offset, query.limit)
        self.iam_audit(authority_action("identity.list", scope), scope, "directory", kind="directory")
        self.commit()
        return page

    def iam_read(self, scope, target, kind):
        return self.run(
            "SELECT identity.iam_p01_read(:digest,:org,:ws,:target,:kind)",
            {**self.parameters(scope), "target": target, "kind": kind},
        ).scalar_one()

    def iam_membership_scopes(self, scope, target, query):
        return self.run(
            "SELECT organization.iam_p01_eligible_scopes(:digest,:org,:target,:search,:offset,:limit)",
            {**self.parameters(scope), "target": target, "search": query.search,
             "offset": query.offset, "limit": query.limit},
        ).scalar_one()

    def id_management_receipt(self, operation_id):
        if self.selected is None:
            raise AuthorizationDenied("Authorize the original operation first")
        scope, action = self.selected
        return self.run(
            "SELECT identity.iam_p01_receipt(:digest,:operation,:org,:ws,:action)",
            {**self.parameters(scope), "operation": operation_id, "action": action},
        ).scalar_one()

    def iam_mutate(self, command, verifier):
        # Stage only. SQL executor applies the command, receipt and Audit together.
        if self.command is not None:
            raise InvalidValue("Only one IAM operation may be staged")
        self.command, self.verifier_value = command, verifier
        if command.expected is None:
            return 1
        return command.expected.value + 1

    def save_id_management_receipt(self, operation_id, receipt):
        if self.command is None or self.command.operation_id != operation_id or self.receipt is not None:
            raise InvalidValue("Receipt must match the one staged command")
        self.receipt = receipt

    def iam_audit(self, action, scope, resource_id, *, kind="principal"):
        if self.event is not None:
            raise InvalidValue("One IAM Audit fact required")
        self.event = AuditEvent(
            self.owner.tokens.identifier(), iam_event_type(action), self.now, scope, action,
            Outcome.SUCCEEDED, "iam-p01", self.request_id, self.request_id, "internal",
            ActorResolution.AUTHENTICATED, principal=self.identity.principal,
            resource=AuditResource(resource_id, kind),
        )
        validate_iam_event(self.event)

    def deny(self, action):
        self.command = self.receipt = None
        self.event = AuditEvent(
            self.owner.tokens.identifier(), iam_event_type(action, denied=True), self.now,
            Scope("platform"), action, Outcome.DENIED, "iam-p01", self.request_id,
            self.request_id, "internal", ActorResolution.AUTHENTICATED,
            principal=self.identity.principal,
        )
        self.commit()

    def commit(self):
        if self.event is None:
            raise DependencyUnavailable("Mandatory IAM Audit unavailable")
        if self.command is not None and (
            self.receipt is None or self.event.action != self.command.action
            or self.event.scope != self.command.scope
            or self.event.resource is None or self.event.resource.resource_id != self.command.target
        ):
            raise InvalidValue("Mutation, receipt and Audit must identify the same operation")
        validate_iam_event(self.event)
        event = self.event
        audit = {
            "id": event.audit_event_id, "type": event.event_type.value,
            "occurred": event.occurred_at.isoformat(), "action": event.action,
            "outcome": event.outcome.value, "request": event.request_id,
            "resource": event.resource.resource_id if event.resource else None,
            "kind": event.resource.kind if event.resource else None,
            "digest": compute_digest(event), "scope": scope_contract(event.scope),
            "principal": event.principal.principal_id if event.principal else None,
        }
        # Absence and JSON null differ: create rejects even a null expectedVersion key.
        command = _command_document(self.command)
        value = self.run(
            "SELECT governance.iam_p01_execute(:digest,CAST(:command AS jsonb),"
            "CAST(:receipt AS jsonb),CAST(:audit AS jsonb),:verifier)",
            {"digest": self.digest,
             "command": json.dumps(command) if command is not None else None,
             "receipt": json.dumps(self.receipt) if self.receipt is not None else None,
             "audit": json.dumps(audit),
             "verifier": self.verifier_value.value if self.command and self.verifier_value else None},
        ).scalar_one()
        if value is not True:
            raise DependencyUnavailable("Atomic IAM completion rejected")
        try:
            database_call(self.connection.commit)
        finally:
            self.finished = True
