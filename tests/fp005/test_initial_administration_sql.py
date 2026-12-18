"""SEC-01 staging and migration source evidence, with no actual SQL execution."""

import hashlib
import re
import runpy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from eaag_application.coordination.initial_administration_staging import InitialAdministrationStager
from eaag_application.governance import assemble_candidates
from eaag_application.organizations.ports import OrganizationScope
from eaag_application.policy.ports import ManagementFacts
from eaag_domain.errors import (
    AuthorizationDenied,
    DependencyUnavailable,
    InvariantViolation,
    ScopeMismatch,
)
from eaag_domain.governance import Role, RoleAssignment, Scope, permission
from eaag_domain.identity import AuthenticatedIdentity, AuthenticationContext
from eaag_domain.organizations import (
    Organization,
    OrganizationSettings,
    Workspace,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
)
from eaag_domain.policy import Effect, Evaluation, Obligation
from eaag_domain.values import (
    BusinessTimezone,
    ConcurrencyVersion,
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    WorkspaceId,
)
from eaag_persistence.fp005_initial_administration import (
    ORG_PERMISSIONS,
    WS_PERMISSIONS,
    FP005InitialAdministrationStorage,
)
from eaag_persistence.fp005_resources import BorrowedResourceTransaction
from eaag_persistence.fp005_unit_of_work import FP005ResourceUnitOfWork
from eaag_persistence.memory_management import ORG_PERMISSIONS as MEMORY_ORG_PERMISSIONS
from eaag_persistence.memory_management import WS_PERMISSIONS as MEMORY_WS_PERMISSIONS
from eaag_policy_engine.reference import ReferenceEvaluator
from sqlalchemy import Connection, RootTransaction
from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[2]
SQL = ROOT / "infrastructure/database/migrations/versions/fp005_003_initial_administration.sql"
NOW = datetime(2026, 1, 1, tzinfo=UTC)


class Fixture:
    def __init__(self):
        self.actor = PrincipalReference("synthetic-actor", PrincipalType.HUMAN_USER)
        self.admin = PrincipalReference("synthetic-admin", PrincipalType.HUMAN_USER)
        self.org = Organization.create(
            OrganizationId("org-a"), ResourceName("Organization A"), self.admin,
            OrganizationSettings(BusinessTimezone("UTC"), "en"), NOW,
        )
        settings, ws_id = WorkspaceSettings(), WorkspaceId("default-a")
        self.ws = Workspace.create(
            ws_id, self.org, ResourceName("Default Workspace"), self.admin, settings, NOW,
            WorkspacePolicyCompatibility(self.org.organization_id, ws_id, self.org.version,
                                         settings, True),
        )
        self.scope = OrganizationScope(self.org.organization_id)
        self.connection = Mock(spec=Connection)
        self.connection.in_transaction.return_value = True
        self.failed = False
        self.calls = []
        self.fail_write = None
        self.disabled = None
        self.bad_member = None
        self.mutate_grant_rows = lambda rows: rows
        self.connection.execute.side_effect = self.execute
        self.tokens = Mock()
        self.tokens.identifier.side_effect = ("role-org", "role-ws", "assign-org", "assign-ws")
        self.borrowed = BorrowedResourceTransaction(
            self.connection, self.require_active, self.mark_failed,
        )
        self.storage = FP005InitialAdministrationStorage(self.borrowed, self.scope, self.tokens)
        self.operator = Mock()
        self.operator.permit.return_value = True
        self.authority = Mock()
        self.authority.platform_facts.return_value = self.platform_facts()
        self.audit = Mock()
        self.audit.stage_initial_audit.return_value = True
        self.policy = ReferenceEvaluator()
        self.clock = Mock()
        self.clock.now.return_value = NOW

    def platform_facts(
        self, *, principal=None, permissions=("organization.create",), expired=False,
    ):
        principal = principal or self.actor
        scope = Scope("platform")
        identity = AuthenticatedIdentity(principal, AuthenticationContext(
            "eaag-local-isolated", principal.principal_id, "synthetic-session",
            NOW - timedelta(minutes=5), NOW - timedelta(seconds=1) if expired
            else NOW + timedelta(minutes=5), ("password",), "single-factor",
        ))
        roles = () if not permissions else (Role(
            "candidate-initial-platform", ResourceName("Initial platform role"),
            scope, permissions, ConcurrencyVersion(1),
        ),)
        assignments = () if not roles else (RoleAssignment(
            "candidate-initial-assignment", principal, roles[0].role_id, scope,
            ConcurrencyVersion(1),
        ),)
        candidates = assemble_candidates(principal, scope, (), assignments, roles, NOW)
        return ManagementFacts(identity, scope, candidates, True, True, True)

    def require_active(self):
        if self.failed:
            raise InvariantViolation("Test transaction rollback-only")

    def mark_failed(self):
        self.failed = True

    def grant_rows(self):
        rows = []
        for kind, ws, role_id, assignment_id, permissions in (
            ("organization", None, "role-org", "assign-org", ORG_PERMISSIONS),
            ("workspace", self.ws.workspace_id.value, "role-ws", "assign-ws", WS_PERMISSIONS),
        ):
            scope = Scope(kind, self.org.organization_id,
                          self.ws.workspace_id if kind == "workspace" else None)
            for name in permissions:
                item = permission(name, scope)
                rows.append(dict(
                    org=self.org.organization_id.value, ws=ws, subject=self.admin.principal_id,
                    principal_type="human-user", assignment_id=assignment_id,
                    assignment_status="active", assignment_version=1, role_id=role_id,
                    role_name="Explicit initial management", role_version=1, scope_type=kind,
                    permission_id=item.permission_id, permission_action=item.action,
                    permission_scope=item.scope_type, permission_owner=item.owner,
                ))
        return rows

    def execute(self, statement, parameters=None):
        sql = str(statement)
        self.calls.append((sql, parameters))
        result = Mock()
        result.scalar_one.return_value = self.fail_write is None or self.fail_write not in sql
        if "identity.principal_eligibility" in sql:
            pid = parameters["principal_id"]
            result.mappings.return_value.one_or_none.return_value = {
                "principal_id": pid, "principal_type": "human-user",
                "status": "disabled" if pid == self.disabled else "active", "version": 1,
            }
        elif "fp005_initial_membership_facts" in sql:
            row = parameters | dict(org_status="active", ws_status="active",
                                    org_version=1, ws_version=1)
            if self.bad_member:
                row.update(self.bad_member)
            result.mappings.return_value.one_or_none.return_value = row
        elif "fp005_initial_grant_facts" in sql:
            result.mappings.return_value.all.return_value = self.mutate_grant_rows(
                self.grant_rows(),
            )
        return result

    def stage(self, **changes):
        args = dict(actor=self.actor, organization=self.org, workspace=self.ws,
                    administrator=self.admin) | changes
        return InitialAdministrationStager(
            self.storage, self.authority, self.policy, self.audit, self.operator, self.clock,
        ).stage(**args)

    def assert_no_transaction_control(self):
        self.connection.begin.assert_not_called()
        self.connection.commit.assert_not_called()
        self.connection.rollback.assert_not_called()
        self.connection.close.assert_not_called()

    def writes(self):
        return [sql for sql, _ in self.calls if any(word in sql for word in (
            "fp005_resource_org_add", "fp005_resource_ws_add", "fp005_initial_memberships(",
            "fp005_initial_grants(",
        ))]


def test_exact_permission_parity_and_independent_scope():
    assert ORG_PERMISSIONS == MEMORY_ORG_PERMISSIONS
    assert WS_PERMISSIONS == MEMORY_WS_PERMISSIONS
    assert set(ORG_PERMISSIONS).isdisjoint(WS_PERMISSIONS)
    assert "membership.manage" not in ORG_PERMISSIONS
    assert "role.manage" not in ORG_PERMISSIONS
    assert "organization.create" not in ORG_PERMISSIONS


def test_real_existing_policy_and_coordinator_over_private_adapter():
    f = Fixture()
    result = f.stage()
    assert result.principal == f.admin
    assert result.organization_scope == Scope("organization", f.org.organization_id)
    assert result.workspace_scope == Scope("workspace", f.org.organization_id, f.ws.workspace_id)
    f.operator.permit.assert_called_once_with(
        "organization.initial-administration", f.admin.principal_id,
    )
    f.audit.stage_initial_audit.assert_called_once_with(f.actor, result)
    assert len(f.writes()) == 4
    assert len(f.calls) == 8  # two Identity projections, four writes, two readbacks
    assert not f.failed
    f.assert_no_transaction_control()


def test_exact_parameters_and_no_caller_permission_list():
    f = Fixture()
    f.stage()
    statement, values = next((sql, p) for sql, p in f.calls if "fp005_initial_grants(" in sql)
    assert "permissions" not in statement
    assert values == dict(org="org-a", ws="default-a", subject="synthetic-admin",
                          org_role="role-org", ws_role="role-ws", org_assignment="assign-org",
                          ws_assignment="assign-ws")


def test_storage_returns_typed_readback_not_insert_acknowledgement():
    f = Fixture()
    org, ws, roles, assignments = f.storage.stage_new(f.org, f.ws, f.admin)
    assert org.principal_id == ws.principal_id == f.admin.principal_id
    assert org.version == ws.version == ConcurrencyVersion(1)
    assert roles[0].scope.kind == "organization" and roles[1].scope.kind == "workspace"
    assert set(roles[0].permissions) == set(ORG_PERMISSIONS)
    assert set(roles[1].permissions) == set(WS_PERMISSIONS)
    assert tuple(a.principal for a in assignments) == (f.admin, f.admin)
    f.assert_no_transaction_control()


@pytest.mark.parametrize("disabled", ["synthetic-actor", "synthetic-admin"])
def test_disabled_actor_or_selected_admin_denied_before_effects(disabled):
    f = Fixture()
    f.disabled = disabled
    with pytest.raises(AuthorizationDenied):
        f.stage()
    assert not f.writes() and f.failed
    f.audit.stage_initial_audit.assert_not_called()


def test_missing_operator_approval_denies_before_any_sql():
    f = Fixture()
    f.operator.permit.return_value = False
    with pytest.raises(AuthorizationDenied):
        f.stage()
    assert not f.calls and f.failed


@pytest.mark.parametrize("kind", ["wrong-actor", "expired-session", "no-grant", "wrong-scope"])
def test_authoritative_platform_denial_before_write(kind):
    f = Fixture()
    facts = {
        "wrong-actor": f.platform_facts(principal=f.admin),
        "expired-session": f.platform_facts(expired=True),
        "no-grant": f.platform_facts(permissions=()),
        "wrong-scope": replace(
            f.platform_facts(), scope=Scope("organization", f.org.organization_id),
        ),
    }[kind]
    f.authority.platform_facts.return_value = facts
    with pytest.raises(AuthorizationDenied):
        f.stage()
    assert not f.writes() and f.failed


def test_caller_cannot_select_nonhuman_initial_administrator():
    f = Fixture()
    other = PrincipalReference("synthetic-service", PrincipalType.SERVICE_ACCOUNT)
    with pytest.raises(AuthorizationDenied):
        f.stage(organization=replace(f.org, owner=other), workspace=replace(f.ws, owner=other),
                administrator=other)
    assert not f.writes() and f.failed


@pytest.mark.parametrize("field,value", [
    ("organization_id", OrganizationId("foreign-org")),
    ("owner", PrincipalReference("foreign-owner", PrincipalType.HUMAN_USER)),
])
def test_foreign_workspace_or_owner_denied(field, value):
    f = Fixture()
    # Clear historical pending event in the synthetic malformed projection.
    workspace = replace(f.ws, pending_events=(), **{field: value})
    with pytest.raises(ScopeMismatch):
        f.stage(workspace=workspace)
    assert not f.writes() and f.failed


def test_nondefault_workspace_not_eligible_for_initial_grants():
    f = Fixture()
    with pytest.raises(InvariantViolation):
        f.stage(workspace=replace(f.ws, name=ResourceName("Another workspace")))
    assert not f.writes() and f.failed


def test_duplicate_generated_ids_denied_before_write():
    f = Fixture()
    f.tokens.identifier.side_effect = ("same-id",) * 4
    with pytest.raises(InvariantViolation):
        f.stage()
    assert not f.writes() and f.failed


@pytest.mark.parametrize("function,count", [
    ("fp005_resource_org_add", 1), ("fp005_resource_ws_add", 2),
    ("fp005_initial_memberships(", 3), ("fp005_initial_grants(", 4),
])
def test_write_failure_latches_root_and_stops_later_effects(function, count):
    f = Fixture()
    f.fail_write = function
    with pytest.raises((DependencyUnavailable, InvariantViolation)):
        f.stage()
    assert len(f.writes()) == count and f.failed
    f.audit.stage_initial_audit.assert_not_called()
    with pytest.raises(InvariantViolation):
        f.storage.perform(lambda: None)
    f.assert_no_transaction_control()


@pytest.mark.parametrize("member", [
    {"org_status": "revoked"}, {"ws_version": 2}, {"subject": "foreign-subject"},
    {"ws": "foreign-workspace"},
])
def test_missing_or_changed_membership_readback_denied(member):
    f = Fixture()
    f.bad_member = member
    with pytest.raises(AuthorizationDenied):
        f.stage()
    assert f.failed
    f.audit.stage_initial_audit.assert_not_called()


@pytest.mark.parametrize("change", [
    "missing", "duplicate", "wrong-subject", "wrong-scope",
    "extra-permission", "wrong-action", "revoked", "wrong-version",
])
def test_grant_readback_must_match_exact_plan(change):
    f = Fixture()

    def alter(rows):
        if change == "missing":
            return rows[:-1]
        if change == "duplicate":
            return rows + [rows[0]]
        updates = {
            "wrong-subject": {"subject": "foreign-subject"},
            "wrong-scope": {"ws": "other-workspace"},
            "extra-permission": {"permission_id": "role.manage"},
            "wrong-action": {"permission_action": "role.edit"},
            "revoked": {"assignment_status": "revoked"},
            "wrong-version": {"role_version": 2},
        }
        rows[0].update(updates[change])
        return rows

    f.mutate_grant_rows = alter
    with pytest.raises(AuthorizationDenied):
        f.stage()
    assert f.failed
    f.audit.stage_initial_audit.assert_not_called()


def test_initial_policy_denial_after_staging_latches_root():
    f = Fixture()
    with patch.object(f.policy, "evaluate_initial_administration", return_value=Evaluation(
        Effect.DENY, "no-scoped-permit",
    )):
        with pytest.raises(AuthorizationDenied):
            f.stage()
    assert len(f.writes()) == 4 and f.failed
    f.audit.stage_initial_audit.assert_not_called()


def test_organization_settings_policy_denies_before_any_write():
    f = Fixture()
    with patch.object(f.policy, "evaluate_organization_settings", return_value=Evaluation(
        Effect.DENY, "no-scoped-permit",
    )):
        with pytest.raises(AuthorizationDenied):
            f.stage()
    assert not f.writes() and f.failed


def test_workspace_settings_policy_fact_must_match_exact_scope():
    f = Fixture()
    wrong = WorkspacePolicyCompatibility(
        f.org.organization_id, WorkspaceId("another-workspace"), f.org.version, f.ws.settings, True,
    )
    with patch.object(f.policy, "evaluate_workspace_settings", return_value=wrong):
        with pytest.raises(ScopeMismatch):
            f.stage()
    assert not f.writes() and f.failed


def test_initial_policy_unenforced_obligation_is_denied():
    f = Fixture()
    obligation = Obligation("max-rows", 1, Scope("organization", f.org.organization_id))
    with patch.object(f.policy, "evaluate_initial_administration", return_value=Evaluation(
        Effect.ALLOW, "isolated-scoped-permit", obligations=(obligation,),
    )):
        with pytest.raises(AuthorizationDenied):
            f.stage()
    assert len(f.writes()) == 4 and f.failed
    f.audit.stage_initial_audit.assert_not_called()


def test_required_audit_unavailable_after_staging_latches_root():
    f = Fixture()
    f.audit.stage_initial_audit.return_value = False
    with pytest.raises(DependencyUnavailable):
        f.stage()
    assert len(f.writes()) == 4 and f.failed
    f.assert_no_transaction_control()


def test_repeated_staging_is_denied_and_cannot_reuse_transaction():
    f = Fixture()
    f.stage()
    # Even though the first invocation was staged, no physical commit occurred.
    with pytest.raises(InvariantViolation):
        f.storage.stage_new(f.org, f.ws, f.admin)
    assert len(f.writes()) == 4 and f.failed


def test_s02_binding_uses_same_borrowed_root_and_never_activates_commit():
    f = Fixture()
    c = f.connection
    root = Mock(spec=RootTransaction)
    root.is_active = True
    current = [None]

    def begin():
        current[0] = root
        return root

    def end():
        current[0] = None
        root.is_active = False

    c.engine = Mock()
    c.engine.url = URL.create("postgresql+psycopg", username="eaag_s03_identity", host="127.0.0.1",
                              port=55485, database="eaag_fp005_controlled")
    c.closed = c.invalidated = False
    c.connection.driver_connection.autocommit = False
    c.in_transaction.side_effect = lambda: current[0] is not None
    c.in_nested_transaction.return_value = False
    c.get_transaction.side_effect = lambda: current[0]
    c.begin.side_effect = begin
    root.rollback.side_effect = end
    unit = FP005ResourceUnitOfWork(c, f.scope)
    with patch("eaag_persistence.fp005_unit_of_work.FP005TargetVerifier.verify_on"):
        with unit:
            f.storage = FP005InitialAdministrationStorage.from_unit(unit, f.tokens)
            f.stage()
            assert f.storage._transaction is unit._resources()
            with pytest.raises(DependencyUnavailable):
                unit.commit()
    root.rollback.assert_called_once()
    root.commit.assert_not_called()
    c.commit.assert_not_called()
    c.close.assert_not_called()


def test_source_migration_is_forward_only_and_has_exact_private_functions():
    source = SQL.read_text("utf-8")
    module = runpy.run_path(str(SQL.with_suffix(".py")))
    assert module["revision"] == "fp005_003" and module["down_revision"] == "fp005_002"
    assert module["SQL_SHA256"] == hashlib.sha256(source.encode("utf-8")).hexdigest()
    functions = re.findall(r"^CREATE FUNCTION ([a-z0-9_.]+)\(", source, re.M)
    assert set(functions) == {
        "organization.fp005_initial_memberships", "organization.fp005_initial_membership_facts",
        "governance.fp005_initial_grants", "governance.fp005_initial_grant_facts",
    }
    assert source.count("SECURITY INVOKER SET search_path=pg_catalog") == 4
    assert source.count("FROM PUBLIC, eaag_s03_identity;") == 4
    assert not re.search(r"^\s*GRANT\s", source, re.M | re.I)
    assert "SECURITY DEFINER" not in source
    assert "BYPASSRLS" not in source
    assert "membership.manage" not in source and "role.manage" not in source
    assert "governance.initial_platform_assignments" not in source
    assert not re.search(r"^\s*(UPDATE|DELETE|TRUNCATE|DROP)\b", source, re.M | re.I)
    assert "current_setting('eaag.organization_id',true)" in source
    org_grants = re.findall(r"\(p_org,p_org_role,'([^']+)','organization'\)", source)
    ws_grants = re.findall(r"\(p_org,p_ws_role,'([^']+)','workspace'\)", source)
    assert set(org_grants) == set(ORG_PERMISSIONS) and len(org_grants) == len(ORG_PERMISSIONS)
    assert set(ws_grants) == set(WS_PERMISSIONS) and len(ws_grants) == len(WS_PERMISSIONS)
    with pytest.raises(AuthorizationDenied):
        module["downgrade"]()


def migration_fixture():
    module = runpy.run_path(str(SQL.with_suffix(".py")))
    up = module["upgrade"]
    c = Mock()
    c.engine.url = URL.create("postgresql+psycopg", username="fp005_provisioner", host="127.0.0.1",
                              port=55485, database="eaag_fp005_controlled")
    c.execute.return_value.one.return_value = (
        "eaag_fp005_controlled", "fp005_provisioner", "fp005_provisioner",
        "eaag-fp005-controlled-synthetic-only-v1", 170007,
    )
    c.execute.return_value.scalars.return_value.all.return_value = ["fp005_002"]
    up.__globals__["context"] = SimpleNamespace(config=SimpleNamespace(attributes={
        "fp005_initial_administration": "fp005-controlled-v1",
    }))
    up.__globals__["op"] = SimpleNamespace(get_bind=lambda: c)
    return up, c


@pytest.mark.parametrize("failure", ["authorization", "endpoint", "marker", "revision"])
def test_migration_guard_refuses_before_mutating_sql(failure):
    up, c = migration_fixture()
    if failure == "authorization":
        up.__globals__["context"].config.attributes.clear()
    elif failure == "endpoint":
        c.engine.url = c.engine.url.set(port=55484)
    elif failure == "marker":
        c.execute.return_value.one.return_value = (
            "eaag_fp004_controlled", "fp005_provisioner", "fp005_provisioner", "wrong", 170007,
        )
    else:
        c.execute.return_value.scalars.return_value.all.return_value = ["fp005_001"]
    with pytest.raises(AuthorizationDenied):
        up()
    c.exec_driver_sql.assert_not_called()


def test_migration_wrapper_reaches_only_reviewed_body_on_mocked_valid_target():
    up, c = migration_fixture()
    up()
    c.exec_driver_sql.assert_called_once_with(SQL.read_text("utf-8"))
