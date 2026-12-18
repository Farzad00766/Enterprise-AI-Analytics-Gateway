"""S04 private projections borrowing the S02 root; never owns a connection.

Private SECURITY INVOKER projection functions are not runtime grants. Before
S05/S06 activation, operational commit and capability verification remain
unavailable. No token, digest or credential is retained in returned facts.
"""

from eaag_application.governance import assemble_candidates
from eaag_application.identity.session_ports import SessionFacts, SessionInput, SessionInputs
from eaag_application.policy.ports import ManagementFacts
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Role, RoleAssignment, Scope, permission
from eaag_domain.values import (
    ConcurrencyVersion,
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    WorkspaceId,
)
from sqlalchemy import text

from eaag_persistence.context_identity import ContextIdentity
from eaag_persistence.fp005_resources import BorrowedResourceTransaction
from eaag_persistence.fp005_unit_of_work import FP005ResourceUnitOfWork


class FP005ManagementContext:
    def __init__(self, transaction: BorrowedResourceTransaction, inputs: SessionInputs, clock):
        if not isinstance(transaction, BorrowedResourceTransaction):
            raise InvalidValue("Borrowed transaction required")
        self._tx, self._inputs, self._clock = transaction, inputs, clock

    @classmethod
    def from_unit(cls, unit: FP005ResourceUnitOfWork, inputs: SessionInputs, clock):
        return cls(unit._resources(), inputs, clock)

    def mark_failed(self):
        self._tx._failed = True
        self._tx._mark_failed()

    def _query(self, sql, parameters):
        return self._tx.perform(lambda: self._tx._execute(text(sql), parameters))

    def projection(self, authentication: SessionInput, scope: Scope) -> ManagementFacts:
        value = self._tx.perform(lambda: self._projection(authentication, scope))
        return self._tx.perform(lambda: value)

    def confirm_current(self, authentication):
        def verify():
            facts = ContextIdentity(self._tx._connection, self._inputs).authentication(
                authentication,
            )
            now = self._clock.now()
            if not facts.identity.authentication.authenticated_at <= now < facts.valid_until:
                raise AuthorizationDenied("Scoped resource unavailable")
        self._tx.perform(verify)
        self._tx.perform(lambda: None)

    def discovery_candidates(self, authentication, parent):
        def acquire():
            if not isinstance(parent, Scope) or parent.kind not in {"platform", "organization"}:
                raise AuthorizationDenied("Scoped resource unavailable")
            # Validate session and take the same complete lock order without
            # requiring a platform grant merely to discover one's own tenants.
            connection = self._tx._connection
            for schema in ("identity", "organization", "governance"):
                self._query(f"SELECT {schema}.fp005_context_lock()", {})
            session = ContextIdentity(connection, self._inputs).authentication(authentication)
            if not self._clock.now() < session.valid_until:
                raise AuthorizationDenied("Scoped resource unavailable")
            rows = self._query(
                "SELECT * FROM organization.fp005_context_candidates(:digest,:org)",
                {
                    "digest": self._inputs.identity_adapter_digest(authentication),
                    "org": parent.organization_id.value if parent.organization_id else None,
                },
            ).mappings().all()
            if len(rows) > 1024:
                raise DependencyUnavailable("Management discovery bound exceeded")
            if parent.kind == "organization" and any(
                row["organization_id"] != parent.organization_id.value for row in rows
            ):
                raise AuthorizationDenied("Scoped resource unavailable")
            return tuple(
                Scope("organization", OrganizationId(row["organization_id"]))
                if parent.kind == "platform" else Scope(
                    "workspace", OrganizationId(row["organization_id"]),
                    WorkspaceId(row["workspace_id"]),
                ) for row in rows
            )
        return self._tx.perform(acquire)

    def _projection(self, authentication, scope):
        if type(authentication) is not SessionInput or not isinstance(scope, Scope):
            raise AuthorizationDenied("Scoped resource unavailable")
        connection = self._tx._connection
        # Fixed locking order: Identity installation lock then owning schema
        # authorization tables. These private INVOKER helpers acquire SHARE
        # locks until the root ends. No implicit isolation-level change.
        self._query("SELECT identity.fp005_context_lock()", {})
        self._query("SELECT organization.fp005_context_lock()", {})
        self._query("SELECT governance.fp005_context_lock()", {})
        identity = ContextIdentity(connection, self._inputs)
        session = identity.authentication(authentication)
        now = self._clock.now()
        if not isinstance(session, SessionFacts) or not (
            session.identity.authentication.authenticated_at <= now < session.valid_until
            <= session.identity.authentication.expires_at
        ):
            raise AuthorizationDenied("Scoped resource unavailable")
        # READ COMMITTED is required so acquisition after lock waiting sees
        # completed revocation writes, rather than a pre-wait snapshot.
        isolation = self._query("SHOW transaction_isolation", {}).scalar_one()
        if isolation != "read committed":
            raise AuthorizationDenied("Management context isolation unavailable")
        params = {
            "digest": self._inputs.identity_adapter_digest(authentication),
            "org": scope.organization_id.value if scope.organization_id else None,
            "ws": scope.workspace_id.value if scope.workspace_id else None,
        }
        principal = session.identity.principal
        if scope.kind == "platform":
            rows = self._query(
                "SELECT * FROM governance.fp005_context_platform(:digest)", params,
            ).mappings().all()
            roles, assignments = self._decode(rows, principal, scope)
            candidates = assemble_candidates(principal, scope, (), assignments, roles, now)
            return ManagementFacts(session.identity, scope, candidates, True, True, True)
        membership = self._query(
            "SELECT * FROM organization.fp005_context_membership(:digest,:org,:ws)", params,
        ).mappings().one_or_none()
        if membership is None or membership["principal_id"] != principal.principal_id:
            raise AuthorizationDenied("Scoped resource unavailable")
        if (
            membership["organization_id"] != params["org"]
            or membership["workspace_id"] != params["ws"]
        ):
            raise AuthorizationDenied("Scoped resource unavailable")
        versions = (membership["organization_membership_version"],)
        if scope.kind == "workspace":
            versions += (membership["workspace_membership_version"],)
        if any(type(version) is not int or version < 1 for version in versions):
            raise AuthorizationDenied("Scoped resource unavailable")
        rows = self._query(
            "SELECT * FROM governance.fp005_context_roles(:digest,:org,:ws)", params,
        ).mappings().all()
        roles, assignments = self._decode(rows, principal, scope)
        candidates = assemble_candidates(principal, scope, versions, assignments, roles, now)
        return ManagementFacts(
            session.identity, scope, candidates,
            membership["organization_status"] == "active",
            scope.kind == "organization" or membership["workspace_status"] == "active", True,
        )

    @staticmethod
    def _decode(rows, principal, scope):
        roles, assignments = [], []
        for row in rows:
            if PrincipalReference(
                row["principal_id"], PrincipalType(row["principal_type"]),
            ) != principal:
                raise AuthorizationDenied("Scoped resource unavailable")
            items = row["permissions"]
            if not isinstance(items, list) or not items:
                raise AuthorizationDenied("Scoped resource unavailable")
            ids = []
            for item in items:
                recognized = permission(item["id"], scope)
                if item["action"] != recognized.action or item["scope"] != recognized.scope_type:
                    raise AuthorizationDenied("Scoped resource unavailable")
                ids.append(recognized.permission_id)
            roles.append(Role(
                row["role_id"], ResourceName(row["role_name"]), scope,
                tuple(ids), ConcurrencyVersion(row["role_version"]),
            ))
            assignments.append(RoleAssignment(
                row["assignment_id"], principal, row["role_id"], scope,
                ConcurrencyVersion(row["assignment_version"]),
            ))
        return tuple(roles), tuple(assignments)
