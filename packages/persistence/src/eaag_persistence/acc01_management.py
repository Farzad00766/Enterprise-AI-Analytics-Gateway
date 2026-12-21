"""Concrete ManagementStore over narrow owning SQL capabilities.

Planning borrows the single authoritative Identity service's READ COMMITTED root.
It never publishes business state. Issuance uses the separate trusted operator
port; the existing SERIALIZABLE executor alone consumes approval and commits
business plus canonical Audit. No retries, cached permits or Memory fallback.
"""

import json
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import timedelta

from eaag_application.audit.approval_binding import (
    ManagementApprovalBinding,
    organization_payload,
    organization_update_payload,
    workspace_create_hierarchy_payload,
    workspace_create_initial_admin_payload,
    workspace_update_payload,
)
from eaag_application.audit.operation_ports import (
    reset_management_operation,
    set_management_operation,
)
from eaag_application.context.service import ContextResolver
from eaag_application.governance import assemble_candidates
from eaag_application.policy.ports import ManagementFacts
from eaag_domain.audit import (
    ActorResolution, AuditEvent, AuditResource, EventType, Outcome, compute_digest,
)
from eaag_domain.errors import (
    AuthorizationDenied, DependencyUnavailable, InvalidValue, InvariantViolation,
    MissingReference,
)
from eaag_domain.governance import (
    AssignmentInheritanceScope,
    Role,
    RoleAssignment,
    Scope,
    permission,
)
from eaag_domain.organizations import (
    MAX_WORKSPACE_DEPTH,
    Organization,
    OrganizationStatus,
    Workspace,
    WorkspaceHierarchy,
    WorkspaceSettings,
    effective_workspace_lifecycle,
    effective_workspace_lifecycle_from_status,
    invalid_hierarchy,
    resolve_workspace_hierarchy,
)
from eaag_domain.policy import Effect, Evaluation
from eaag_domain.values import (
    ConcurrencyVersion,
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    WorkspaceId,
)

from eaag_persistence.acc01_diagnostics import (
    classify_failure,
    report_failure,
    safe_sqlstate,
)
from eaag_persistence.fp004_identity import CanonicalIdentityStore
from eaag_persistence.fp005_identity import FP005CanonicalIdentityStore
from eaag_persistence.fp005_management_context import FP005ManagementContext
from eaag_persistence.mapping import (
    organization_domain, organization_record, workspace_domain, workspace_record,
)

POLICY_REF = "acc01-controlled-management-v1"


@dataclass(frozen=True, slots=True)
class _InitialWorkspaceAdministration:
    administrator: PrincipalReference
    role_id: str
    assignment_id: str


@contextmanager
def _read_stage(stage):
    """Classify a projection failure without changing its public error mapping."""
    try:
        yield
    except Exception as error:
        if not getattr(error, "acc01_diagnostic_logged", False):
            # The adapter does not independently observe root completion here.
            report_failure(stage=stage, error=error, transaction_outcome="unknown")
            error.acc01_diagnostic_logged = True
        raise


class DemoIdentityStore(FP005CanonicalIdentityStore):
    """Explicit demo Identity store; still the single canonical Identity service."""

    def __init__(self, engine, verifier):
        CanonicalIdentityStore.__init__(
            self, engine, port=55489, target="fp005",
            verifier=verifier, audit_contract="fp005-bounded",
        )


class TrustedManagementIssuer:
    """Host-only binding: neither credentials nor operator identity come from HTTP.

    The operator/subject are explicitly provisioned active humans. SQL independently
    verifies both, the distinct actor, current actor authority and payload/session.
    This object has no route and does not provide general identity administration.
    """

    def __init__(self, composition, *, operator, initial_administrator):
        if operator == initial_administrator:
            raise InvalidValue("Distinct operator and initial administrator required")
        self._composition = composition
        self.operator, self.initial_administrator = operator, initial_administrator

    def issue(self, binding):
        operation = getattr(binding, "operation", None)
        if (
            not isinstance(binding, ManagementApprovalBinding)
            or binding.operator != self.operator
            or (binding.operation == "organization.create"
                and binding.subject != self.initial_administrator)
        ):
            failure = AuthorizationDenied("Trusted issuer binding denied")
            report_failure(
                operation=operation, stage="approval_binding", error=failure,
                category="authorization_denied", transaction_outcome="not_started",
            )
            failure.acc01_diagnostic_logged = True
            raise failure
        try:
            issued = self._composition.issue(binding)
        except Exception as error:
            if not getattr(error, "acc01_diagnostic_logged", False):
                report_failure(
                    operation=operation, stage="approval_issue", error=error,
                    category=classify_failure(error),
                    transaction_outcome="not_started",
                )
                error.acc01_diagnostic_logged = True
            raise
        if issued is not True:
            failure = DependencyUnavailable("Required bound approval unavailable")
            failure.diagnostic = {
                "step": "approval_issue", "sqlstate": None,
                "category": "dependency_unavailable",
            }
            report_failure(
                operation=operation, stage="approval_issue", error=failure,
                category="dependency_unavailable", transaction_outcome="not_started",
            )
            failure.acc01_diagnostic_logged = True
            raise failure


class PostgreSQLManagementStore:
    persistence_profile = "postgresql"

    def __init__(self, identity_service, evaluator, tokens, clock, *,
                 issuer, composition, readiness, close):
        if not isinstance(issuer, TrustedManagementIssuer):
            raise InvalidValue("Trusted issuer required")
        if any(not callable(item) for item in (readiness, close)):
            raise InvalidValue("Explicit durable lifecycle required")
        self.identity_service, self.evaluator = identity_service, evaluator
        self.tokens, self.clock = tokens, clock
        self.issuer, self.composition = issuer, composition
        self._readiness, self._close = readiness, close

    def begin(self, authentication):
        return PostgreSQLManagementTransaction(self, authentication)

    def runtime_ready(self):
        return self._readiness() is True

    def close(self):
        self._close()


class PostgreSQLManagementTransaction:
    def __init__(self, owner, authentication):
        self.owner, self.authentication = owner, authentication
        self.used = self.finished = self.closed = False
        self.pending = self.audit_intent = None

    def __enter__(self):
        if self.used:
            raise InvalidValue("Single-use management transaction required")
        self.used = True
        self.idtx = self.owner.identity_service.store.begin()
        self.idtx.__enter__()
        try:
            # Lock acquisition precedes authorization and resource reads. The
            # owning SECURITY DEFINER capability takes identity, organization,
            # governance SHARE locks in that fixed order.
            self.idtx.run("SELECT organization.acc01_read_lock()")
            self.identity = self.owner.identity_service.authenticate_on(
                self.idtx, self.authentication,
            )
            self.now = self.owner.clock.now()
            return self
        except BaseException:
            self._close_read()
            raise

    def _active(self):
        if self.finished or self.closed:
            raise DependencyUnavailable("Management transaction is no longer active")

    def _close_read(self):
        if not self.closed:
            self.closed = True
            self.idtx.__exit__(None, None, None)

    def __exit__(self, *error):
        self._close_read()

    def _parameters(self, scope=None):
        self._active()
        return {
            "digest": self.owner.tokens.digest(self.authentication),
            "org": scope.organization_id.value if scope and scope.organization_id else None,
            "ws": scope.workspace_id.value if scope and scope.workspace_id else None,
        }

    @staticmethod
    def _lineage_from_rows(rows, scope):
        values = []
        for row in rows:
            value = workspace_domain(row)
            if value.organization_id != scope.organization_id:
                raise AuthorizationDenied("Scoped resource unavailable")
            values.append(value)
        if len(values) > MAX_WORKSPACE_DEPTH + 1:
            raise DependencyUnavailable("Workspace hierarchy bound exceeded")
        target = next(
            (item for item in values if item.workspace_id == scope.workspace_id), None,
        )
        if target is None:
            return invalid_hierarchy()
        catalog = {
            item.workspace_id: item for item in values
            if item.workspace_id != target.workspace_id
        }
        return resolve_workspace_hierarchy(target, catalog)

    def _decode_hierarchical_roles(self, rows, scope, ancestor_ids):
        principal = self.identity.principal
        roles, assignments = [], []
        allowed_anchors = {scope.workspace_id, *ancestor_ids}
        for row in rows:
            if (
                row["principal_id"] != principal.principal_id
                or row["principal_type"] != principal.principal_type.value
            ):
                raise AuthorizationDenied("Scoped resource unavailable")
            items = row["permissions"]
            if not isinstance(items, list) or not items:
                raise AuthorizationDenied("Scoped resource unavailable")
            ids = []
            for item in items:
                recognized = permission(item["id"], scope)
                if (
                    item["action"] != recognized.action
                    or item["scope"] != recognized.scope_type
                ):
                    raise AuthorizationDenied("Scoped resource unavailable")
                ids.append(recognized.permission_id)
            anchor_id = WorkspaceId(row["role_workspace_id"])
            if (
                row["role_scope_type"] != "workspace"
                or anchor_id not in allowed_anchors
            ):
                raise AuthorizationDenied("Scoped resource unavailable")
            anchor = Scope("workspace", scope.organization_id, anchor_id)
            roles.append(Role(
                row["role_id"], ResourceName(row["role_name"]), anchor,
                tuple(ids), ConcurrencyVersion(row["role_version"]),
            ))
            assignments.append(RoleAssignment(
                row["assignment_id"], principal, row["role_id"], anchor,
                ConcurrencyVersion(row["assignment_version"]), "active",
                AssignmentInheritanceScope(row["inheritance_scope"]),
            ))
        return tuple(roles), tuple(assignments)

    def organization_status(self, organization_id):
        self._active()
        value = self.idtx.run(
            "SELECT organization.acc01_organization_status(:digest,:org)",
            {
                "digest": self.owner.tokens.digest(self.authentication),
                "org": organization_id.value,
            },
        ).scalar_one_or_none()
        return OrganizationStatus(value) if value is not None else None

    def workspace_hierarchy(self, scope):
        self._active()
        if scope.kind != "workspace":
            return WorkspaceHierarchy()
        params = self._parameters(scope)
        rows = self.idtx.run(
            "SELECT * FROM organization.acc01_workspace_lineage(:digest,:org,:ws)", params,
        ).mappings().all()
        return self._lineage_from_rows(rows, scope)

    def facts(self, scope):
        params = self._parameters(scope)
        ancestor_ids = ()
        if scope.kind == "workspace":
            with _read_stage("discovery_roles_projection"):
                rows = self.idtx.run(
                    "SELECT * FROM governance.acc01_workspace_roles(:digest,:org,:ws)", params,
                ).mappings().all()
            with _read_stage("discovery_hierarchy_projection"):
                lineage_rows = self.idtx.run(
                    "SELECT * FROM organization.acc01_workspace_lineage(:digest,:org,:ws)", params,
                ).mappings().all()
            hierarchy = self._lineage_from_rows(lineage_rows, scope)
            if hierarchy.valid:
                ancestor_ids = tuple(item.workspace_id for item in hierarchy.ancestors)
            with _read_stage("discovery_roles_decode"):
                roles, assignments = self._decode_hierarchical_roles(
                    rows, scope, ancestor_ids,
                )
        else:
            with _read_stage("discovery_roles_projection"):
                rows = self.idtx.run(
                    "SELECT * FROM governance.acc01_roles(:digest,:org,:ws)", params,
                ).mappings().all()
            with _read_stage("discovery_roles_decode"):
                roles, assignments = FP005ManagementContext._decode(
                    rows, self.identity.principal, scope,
                )
        versions, org_active, ws_active, member = (), True, True, True
        if scope.kind != "platform":
            with _read_stage("discovery_membership_projection"):
                membership = self.idtx.run(
                    "SELECT * FROM organization.acc01_membership(:digest,:org,:ws)", params,
                ).mappings().one_or_none()
            if membership is None:
                candidates = assemble_candidates(
                    self.identity.principal, scope, (), (), (), self.now,
                )
                return ManagementFacts(self.identity, scope, candidates, False, False, False)
            if (
                membership["principal_id"] != self.identity.principal.principal_id
                or membership["organization_id"] != params["org"]
                or membership["workspace_id"] != params["ws"]
            ):
                with _read_stage("discovery_membership_binding"):
                    raise AuthorizationDenied("Scoped resource unavailable")
            versions = (membership["organization_membership_version"],)
            if scope.kind == "workspace":
                versions += (membership["workspace_membership_version"],)
            org_active = membership["organization_status"] == "active"
            if scope.kind == "workspace":
                # Rehydrate the target row only through the bounded lineage read;
                # no hidden ancestor identity is disclosed outside this transaction.
                workspace_rows = {}
                for row in lineage_rows:
                    value = workspace_domain(row)
                    workspace_rows[value.workspace_id] = value
                target = workspace_rows.get(scope.workspace_id)
                if target is None:
                    ws_active = False
                else:
                    effective = effective_workspace_lifecycle_from_status(
                        OrganizationStatus(membership["organization_status"]),
                        target,
                        hierarchy,
                    )
                    ws_active = effective.active
            else:
                ws_active = True
        candidates = assemble_candidates(
            self.identity.principal, scope, versions, assignments, roles, self.now,
            ancestor_workspace_ids=ancestor_ids if scope.kind == "workspace" else (),
        )
        return ManagementFacts(
            self.identity, scope, candidates, org_active, ws_active, member,
        )

    def decide(self, action, scope, *, recovery=False):
        token = set_management_operation(action)
        try:
            return self._decide_on(action, scope, recovery=recovery)
        finally:
            reset_management_operation(token)

    def _decide_on(self, action, scope, *, recovery=False):
        facts = self.facts(scope)
        # Candidates and evaluation must share the same captured transaction
        # time; a later wall-clock reading would make valid permits stale.
        now = self.now
        try:
            ContextResolver.require_management_projection(facts, now, action, recovery=recovery)
        except AuthorizationDenied:
            return Evaluation(Effect.DENY, "no-scoped-permit")
        return self.owner.evaluator.evaluate_management(facts, action, now, recovery)

    def organization(self, scope):
        row = self.idtx.run(
            "SELECT * FROM organization.acc01_organization(:digest,:org)",
            self._parameters(scope),
        ).mappings().one_or_none()
        return organization_domain(row) if row is not None else None

    def workspace(self, scope):
        row = self.idtx.run(
            "SELECT * FROM organization.acc01_workspace(:digest,:org,:ws)",
            self._parameters(scope),
        ).mappings().one_or_none()
        return workspace_domain(row) if row is not None else None

    def _candidates(self, parent):
        with _read_stage("discovery_candidates_projection"):
            rows = self.idtx.run(
                "SELECT * FROM organization.acc01_candidates(:digest,:org)",
                self._parameters(parent),
            ).mappings().all()
        if len(rows) > 1024:
            raise DependencyUnavailable("Management discovery bound exceeded")
        return tuple(
            Scope("organization", OrganizationId(row["organization_id"]))
            if parent.kind == "platform" else Scope(
                "workspace", OrganizationId(row["organization_id"]),
                WorkspaceId(row["workspace_id"]),
            ) for row in rows
        )

    def _visible(self, parent):
        token = set_management_operation(
            "organization.discover" if parent.kind == "platform" else "workspace.discover",
        )
        try:
            return self._visible_on(parent)
        finally:
            reset_management_operation(token)

    def _visible_on(self, parent):
        values = []
        for scope in self._candidates(parent):
            with _read_stage("discovery_authorization"):
                decision = self.decide(scope.kind + ".read", scope, recovery=True)
            if decision.effect is Effect.ALLOW and not decision.obligations:
                with _read_stage("discovery_resource_hydration"):
                    value = self.organization(scope) if scope.kind == "organization" else self.workspace(scope)
                if value is not None:
                    values.append(value)
        return tuple(values)

    def visible_organizations(self):
        return self._visible(Scope("platform"))

    def visible_workspaces(self, scope):
        return self._visible(scope)

    def require_timezone_support(self, identifiers):
        self._active()
        available = set(self.idtx.run("SELECT name FROM pg_catalog.pg_timezone_names").scalars())
        if not set(identifiers) <= available:
            raise DependencyUnavailable("Required timezone reference rules unavailable")

    def principal_candidates(self, scope, page):
        self._active()
        parameters = {**self._parameters(scope), "search": page.search,
                      "offset": page.offset, "limit": page.limit}
        value = self.idtx.run(
            "SELECT organization.acc01_principal_discovery(:digest,:org,:search,:offset,:limit)",
            parameters,
        ).scalar_one()
        if (
            not isinstance(value, dict) or set(value) != {"items", "total"}
            or type(value["items"]) is not list or type(value["total"]) is not int
            or value["total"] < len(value["items"]) or len(value["items"]) > page.limit
        ):
            raise DependencyUnavailable("Principal discovery projection unavailable")
        for item in value["items"]:
            if not isinstance(item, dict) or set(item) != {"principalId", "displayName"}:
                raise DependencyUnavailable("Principal discovery projection unavailable")
            try:
                PrincipalReference(item["principalId"], PrincipalType.HUMAN_USER)
                ResourceName(item["displayName"])
            except InvalidValue:
                raise DependencyUnavailable("Principal discovery projection unavailable") from None
        identifiers = [item["principalId"] for item in value["items"]]
        if identifiers != sorted(set(identifiers)):
            raise DependencyUnavailable("Principal discovery projection unavailable")
        return tuple(value["items"]), value["total"]

    def contexts(self):
        scopes = []
        decision = self.decide("organization.create", Scope("platform"))
        if decision.effect is Effect.ALLOW and not decision.obligations:
            scopes.append(Scope("platform"))
        for org in self.visible_organizations():
            scope = Scope("organization", org.organization_id)
            if org.status.value == "active":
                scopes.append(scope)
            for ws in self.visible_workspaces(scope):
                ws_scope = Scope("workspace", org.organization_id, ws.workspace_id)
                hierarchy = self.workspace_hierarchy(ws_scope)
                if (
                    org.status.value == "active"
                    and effective_workspace_lifecycle_from_status(
                        org.status, ws, hierarchy,
                    ).active
                ):
                    scopes.append(ws_scope)
        return tuple(scopes)

    def workspace_scope(self, workspace_id):
        for org in self.visible_organizations():
            for ws in self.visible_workspaces(Scope("organization", org.organization_id)):
                if ws.workspace_id == workspace_id:
                    return Scope("workspace", org.organization_id, workspace_id)
        raise MissingReference("Scoped resource unavailable")

    def organization_settings_compatible(self, organization, settings):
        decision = self.owner.evaluator.evaluate_organization_settings(organization, settings)
        return decision.effect is Effect.ALLOW and not decision.obligations

    def workspace_compatibility(self, organization, workspace_id, settings):
        return self.owner.evaluator.evaluate_workspace_settings(organization, workspace_id, settings)

    def _stage(self, kind, value, expected=None, extra=None):
        self._active()
        if self.pending is not None:
            raise InvalidValue("Exactly one closed management mutation required")
        self.pending = (kind, value, expected, extra)

    def create_with_default(self, command):
        if command.owner != self.owner.issuer.initial_administrator:
            raise AuthorizationDenied("Explicit initial administrator required")
        account = self.idtx.principal(command.owner.principal_id)
        if account is None or account.reference != command.owner:
            raise AuthorizationDenied("Initial administrator unavailable")
        account.require_active(human=True)
        org_id = OrganizationId(self.owner.tokens.identifier())
        ws_id = WorkspaceId(self.owner.tokens.identifier())
        org = Organization.create(org_id, command.name, command.owner, command.settings, self.now)
        if not self.organization_settings_compatible(org, org.settings):
            raise AuthorizationDenied("Organization settings denied")
        settings = WorkspaceSettings()
        ws = Workspace.create(
            ws_id, org, ResourceName("Default Workspace"), command.owner, settings, self.now,
            self.workspace_compatibility(org, ws_id, settings),
        )
        self._stage("organization.create", org, extra=ws)
        return org, ws

    def create_workspace(
        self, scope, name, parent_workspace_id=None, initial_administrator=None,
    ):
        org = self.organization(scope)
        if org is None:
            raise MissingReference("Scoped resource unavailable")
        if parent_workspace_id is not None:
            if not isinstance(parent_workspace_id, WorkspaceId):
                raise MissingReference("Scoped resource unavailable")
            parent_scope = Scope("workspace", org.organization_id, parent_workspace_id)
            parent = self.workspace(parent_scope)
            if parent is None:
                raise MissingReference("Scoped resource unavailable")
            hierarchy = self.workspace_hierarchy(parent_scope)
            if not hierarchy.valid:
                raise InvariantViolation("Invalid workspace hierarchy")
            if len(hierarchy.ancestors) + 2 > MAX_WORKSPACE_DEPTH:
                raise InvariantViolation("Workspace hierarchy depth exceeded")
            if not effective_workspace_lifecycle(org, parent, hierarchy).active:
                raise InvariantViolation("Parent workspace is not effective active")
        if initial_administrator is not None:
            if (
                not isinstance(initial_administrator, PrincipalReference)
                or initial_administrator.principal_type is not PrincipalType.HUMAN_USER
            ):
                raise AuthorizationDenied("Initial workspace administrator unavailable")
            account = self.idtx.principal(initial_administrator.principal_id)
            if account is None or account.reference != initial_administrator:
                raise AuthorizationDenied("Initial workspace administrator unavailable")
            account.require_active(human=True)
            eligible = self.idtx.run(
                "SELECT organization.acc01_active_organization_member(:org,:principal)",
                {
                    "org": org.organization_id.value,
                    "principal": initial_administrator.principal_id,
                },
            ).scalar_one()
            if eligible is not True:
                raise AuthorizationDenied("Initial workspace administrator unavailable")
        ws_id, settings = WorkspaceId(self.owner.tokens.identifier()), WorkspaceSettings()
        extra = None
        if initial_administrator is not None:
            role_id = self.owner.tokens.identifier()
            assignment_id = self.owner.tokens.identifier()
            if len({ws_id.value, role_id, assignment_id}) != 3:
                raise InvariantViolation("Initial workspace administration identifiers unavailable")
            extra = _InitialWorkspaceAdministration(
                initial_administrator, role_id, assignment_id,
            )
        ws = Workspace.create(
            ws_id, org, name, self.identity.principal, settings, self.now,
            self.workspace_compatibility(org, ws_id, settings),
            parent_workspace_id=parent_workspace_id,
        )
        self._stage("workspace.create", ws, extra=extra)
        return ws

    def save_organization(self, value, expected):
        self._stage("organization.update", value, expected)

    def save_workspace(self, value, expected):
        self._stage("workspace.update", value, expected)

    def audit(self, action, scope, resource_id):
        self._active()
        if self.pending is None or self.audit_intent is not None:
            raise InvalidValue("One business mutation and one Audit intent required")
        self.audit_intent = (action, scope, resource_id)
        return True

    def deny(self, action):
        # Planning never wrote business state. Publish a real canonical ingress
        # denial through the existing Identity participant, never a success event.
        self.pending = None
        self.owner.identity_service._audit(
            self.idtx, "identity.http.denial", "denied", self.identity.principal.principal_id,
        )
        self.idtx.commit_isolated()
        self.finished = True

    def commit(self):
        self._active()
        if self.pending is None or self.audit_intent is None:
            raise DependencyUnavailable("Business and mandatory Audit required")
        kind, value, expected, extra = self.pending
        action, scope, resource_id = self.audit_intent
        if kind.split(".")[0] != action.split(".")[0]:
            raise InvalidValue("Business/Audit action mismatch")
        request = self.owner.tokens.identifier()
        is_organization_create = isinstance(value, Organization) and extra is not None
        is_workspace_initial_admin = (
            kind == "workspace.create"
            and isinstance(extra, _InitialWorkspaceAdministration)
        )
        event_count = 3 if is_organization_create else 2 if is_workspace_initial_admin else 1
        event_ids = [self.owner.tokens.identifier() for _ in range(event_count)]
        policy = POLICY_REF
        stamp = value.updated_at
        params = {"now": stamp, "request_id": request, "name": value.name.value}
        org_value = scope.organization_id.value if scope.organization_id else None
        ws_value = scope.workspace_id.value if scope.workspace_id else None
        if isinstance(value, Organization):
            record = organization_record(value)
            params.update(
                timezone=record["business_timezone"], locale=record["locale"],
                retention=record["retention_policy_ref"], locality=record["locality_policy_ref"],
            )
            if is_organization_create:
                params.update(
                    org_id=value.organization_id.value, workspace_id=extra.workspace_id.value,
                    role_org=self.owner.tokens.identifier(), role_ws=self.owner.tokens.identifier(),
                    assignment_org=self.owner.tokens.identifier(), assignment_ws=self.owner.tokens.identifier(),
                    event_create=event_ids[0], event_workspace=event_ids[1], event_admin=event_ids[2],
                )
                digest = organization_payload(
                    action, None, None, policy, params["org_id"], params["workspace_id"],
                    params["name"], params["timezone"], params["locale"], params["retention"],
                    params["locality"], params["role_org"], params["role_ws"],
                    params["assignment_org"], params["assignment_ws"], request, *event_ids,
                )
                method = "execute_organization_create"
            else:
                params.update(expected=expected.value, event_id=event_ids[0])
                digest = organization_update_payload(
                    action, org_value, policy, expected.value, params["name"], params["timezone"],
                    params["locale"], params["retention"], params["locality"], request, event_ids[0],
                )
                method = "execute_organization_update"
        else:
            record = workspace_record(value)
            params.update(
                timezone=record["business_timezone"],
                policy_refs=json.dumps(record["policy_refs"], separators=(",", ":"), sort_keys=True),
                event_id=event_ids[0],
            )
            if kind == "workspace.create":
                params["workspace_id"] = value.workspace_id.value
                params["parent_workspace_id"] = (
                    value.parent_workspace_id.value
                    if value.parent_workspace_id is not None else None
                )
                # Approval is organization-scoped even though Audit identifies the new workspace.
                scope = Scope("organization", value.organization_id)
                ws_value = None
                if is_workspace_initial_admin:
                    params.update(
                        administrator_id=extra.administrator.principal_id,
                        role_id=extra.role_id,
                        assignment_id=extra.assignment_id,
                        event_admin_id=event_ids[1],
                    )
                    digest = workspace_create_initial_admin_payload(
                        action, org_value, policy, value.workspace_id.value,
                        params["parent_workspace_id"], params["name"],
                        params["timezone"], params["policy_refs"],
                        extra.administrator.principal_id, extra.role_id,
                        extra.assignment_id, request, event_ids[0], event_ids[1],
                    )
                    method = "execute_workspace_create_initial_admin"
                else:
                    digest = workspace_create_hierarchy_payload(
                        action, org_value, policy, value.workspace_id.value,
                        params["parent_workspace_id"], params["name"],
                        params["timezone"], params["policy_refs"], request, event_ids[0],
                    )
                    method = "execute_workspace_create_hierarchy"
            else:
                params["expected"] = expected.value
                digest = workspace_update_payload(
                    action, org_value, policy, ws_value, expected.value, params["name"],
                    params["timezone"], params["policy_refs"], request, event_ids[0],
                )
                method = "execute_workspace_update"
        subject = (
            value.owner if kind == "organization.create"
            else extra.administrator if is_workspace_initial_admin
            else self.identity.principal
        )
        now = self.owner.clock.now()
        binding = ManagementApprovalBinding(
            self.owner.tokens.identifier(), self.owner.tokens.identifier(),
            self.identity.principal, self.owner.issuer.operator, subject,
            action, scope, policy, request, digest,
            self.owner.tokens.digest(self.authentication), now, now + timedelta(seconds=60),
        )
        # Release planning locks before opening the independent issuer/execution
        # roots. Neither a read decision nor these staged values can authorize SQL.
        self._close_read()
        self.finished = True
        operation_token = set_management_operation(action)
        try:
            try:
                self.owner.issuer.issue(binding)
            except Exception as error:
                if not getattr(error, "acc01_diagnostic_logged", False):
                    report_failure(
                        operation=action, stage="approval_issue", error=error,
                        category=classify_failure(error),
                        transaction_outcome="not_started",
                    )
                    error.acc01_diagnostic_logged = True
                raise

            def execute(adapter):
                if is_organization_create:
                    events = [
                        (action, resource_id, "organization", "v1"),
                        ("workspace.create", extra.workspace_id.value, "workspace", "v1"),
                        ("organization.initial-administration", subject.principal_id, "principal", None),
                    ]
                elif is_workspace_initial_admin:
                    events = [
                        (action, resource_id, "workspace", "v1"),
                        ("workspace.initial-administration", extra.administrator.principal_id, "principal", None),
                    ]
                else:
                    events = [(action, resource_id, action.split(".")[0],
                               "v" + str(value.version.value))]
                digests = []
                for event_id, (event_action, resource, resource_kind, revision) in zip(event_ids, events):
                    event = AuditEvent(
                        event_id,
                        EventType.ORGANIZATION_CHANGE if event_action.startswith("organization.")
                        else EventType.WORKSPACE_CHANGE,
                        stamp, Scope("platform"), event_action, Outcome.SUCCEEDED,
                        "controlled-management", request, request, "internal",
                        ActorResolution.AUTHENTICATED, principal=self.identity.principal,
                        resource=AuditResource(resource, resource_kind, revision),
                    )
                    # The SQL executor owns chain linkage; the canonical digest is
                    # the SHA-256 of this immutable event, not a second chain rule.
                    digests.append(compute_digest(event))
                if is_organization_create:
                    params.update(digest_create=digests[0], digest_workspace=digests[1], digest_admin=digests[2])
                elif is_workspace_initial_admin:
                    params.update(event_digest=digests[0], event_admin_digest=digests[1])
                else:
                    params["event_digest"] = digests[0]
                if getattr(adapter, method)(binding, **params) is not True:
                    raise DependencyUnavailable("Mandatory atomic execution rejected")
                return True

            try:
                result = self.owner.composition.execute(execute)
            except Exception as error:
                if not getattr(error, "acc01_diagnostic_logged", False):
                    report_failure(
                        operation=action, stage="management_execution", error=error,
                        category=classify_failure(error),
                        transaction_outcome="not_started",
                    )
                    error.acc01_diagnostic_logged = True
                raise
            if not result.succeeded:
                failure = result.error or DependencyUnavailable("Durable commit unavailable")
                if not getattr(failure, "acc01_diagnostic_logged", False):
                    failure.diagnostic = {
                        "step": "management_execution",
                        "sqlstate": safe_sqlstate(failure),
                        "category": classify_failure(failure),
                    }
                    report_failure(
                        operation=action, stage="management_execution", error=failure,
                        category=classify_failure(failure),
                        transaction_outcome=(
                            result.completion.value.replace("-", "_")
                            if result.completion is not None else "not_established"
                        ),
                    )
                    failure.acc01_diagnostic_logged = True
                raise failure
        finally:
            reset_management_operation(operation_token)
