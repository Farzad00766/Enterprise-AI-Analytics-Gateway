"""S06 capability and execution source contracts; no database execution."""

import ast
import hashlib
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from eaag_application.audit.approval_binding import (
    APPROVAL_OPERATIONS,
    ManagementApprovalBinding,
    payload_digest,
)
from eaag_domain.errors import InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId, PrincipalReference, PrincipalType
from eaag_persistence.fp005_target import (
    APPROVAL_OWNER_ROLE,
    EXECUTION_OWNER_ROLE,
    MANAGEMENT_ROLE,
    OPERATOR_ROLE,
    REVISION,
    FP005TargetVerifier,
)

ROOT = Path(__file__).resolve().parents[2]
VERSIONS = ROOT / "infrastructure/database/migrations/versions"
SQL_006 = VERSIONS / "fp005_006_management_capability.sql"
SQL_007 = VERSIONS / "fp005_007_management_execution.sql"
WRAPPER_007 = SQL_007.with_suffix(".py")
ACTOR = PrincipalReference("actor-s06", PrincipalType.HUMAN_USER)
OPERATOR = PrincipalReference("operator-s06", PrincipalType.HUMAN_USER)
SUBJECT = PrincipalReference("subject-s06", PrincipalType.HUMAN_USER)
NOW = datetime(2026, 12, 17, tzinfo=UTC)
DIGEST = "a" * 64


def binding(**overrides):
    base = {
        "approval_id": "approval-s06",
        "intent_id": "intent-s06",
        "actor": ACTOR,
        "operator": OPERATOR,
        "subject": SUBJECT,
        "operation": "organization.create",
        "scope": Scope("platform"),
        "policy_ref": "policy-s06",
        "correlation_ref": "correlation-s06",
        "payload_digest": DIGEST,
        "session_digest": "b" * 64,
        "issued_at": NOW,
        "expires_at": NOW + timedelta(minutes=5),
    }
    base.update(overrides)
    return ManagementApprovalBinding(**base)


def test_CAP_00_migration_metadata_and_hash_guard():
    text = SQL_007.read_text("utf-8")
    wrapper = WRAPPER_007.read_text("utf-8")
    values = {
        n.targets[0].id: ast.literal_eval(n.value)
        for n in ast.parse(wrapper).body if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name)
    }
    assert values["revision"] == "fp005_007"
    assert values["down_revision"] == "fp005_006"
    assert values["branch_labels"] is None and values["depends_on"] is None
    assert values["SQL_SHA256"] == hashlib.sha256(text.encode()).hexdigest()


def test_CAP_00_verifier_revision_and_roles():
    assert REVISION == "fp005_008"
    assert MANAGEMENT_ROLE == "eaag_fp005_management"
    assert OPERATOR_ROLE == "eaag_fp005_operator"
    assert APPROVAL_OWNER_ROLE == "eaag_fp005_approval_owner"
    assert EXECUTION_OWNER_ROLE == "eaag_fp005_execution_owner"
    assert FP005TargetVerifier(55485).port == 55485
    assert FP005TargetVerifier(55486).profile == "final-fp005-v1"
    assert FP005TargetVerifier(55488).profile == "capacity-fp005-v1"


def test_CAP_00_sql_envelope_definitions_present():
    earlier = SQL_006.read_text("utf-8")
    later = SQL_007.read_text("utf-8")
    for required in (
        "CREATE TABLE governance.fp005_management_approvals",
        "FORCE ROW LEVEL SECURITY",
        "governance.fp005_issue_management_approval",
        "governance.fp005_consume_management_approval",
        "organization.fp005_management_allowed",
        "CREATE OR REPLACE FUNCTION audit.fp005_append_management",
        "CREATE OR REPLACE FUNCTION governance.coordinated_writer_guard",
        "eaag_fp005_management",
        "eaag_fp005_operator",
        "eaag_fp005_approval_owner",
    ):
        assert required in earlier
    for required in (
        "CREATE TABLE governance.fp005_management_intents",
        "governance.fp005_issue_management_approval_bound",
        "governance.fp005_begin_management_execution",
        "governance.fp005_execute_organization_create",
        "governance.fp005_execute_organization_update",
        "governance.fp005_execute_workspace_create",
        "governance.fp005_execute_workspace_update",
        "eaag_fp005_execution_owner",
    ):
        assert required in later
    # Old standalone paths are revoked, not left usable.
    assert "FROM eaag_fp005_operator;" in later
    assert "FROM eaag_fp005_management;" in later
    assert "FROM PUBLIC;" in later


def test_CAP_00_audit_isolation_accepts_both_and_rejects_others_source():
    body = SQL_006.read_text("utf-8")
    isolation = "current_setting('transaction_isolation') NOT IN ('read committed','serializable')"
    assert isolation in body


def test_CAP_00_guard_refinement_is_bounded_and_serializable_gated():
    text = SQL_006.read_text("utf-8")
    guard = text.split("CREATE OR REPLACE FUNCTION governance.coordinated_writer_guard()", 1)[1]
    guard = guard.split("END $$;", 1)[0]
    assert "'eaag_s041_coordination','eaag_fp005_management'" in guard
    assert "current_setting('transaction_isolation')<>'serializable'" in guard
    assert "'eaag_s02_migrator','eaag_s02_admin'" in guard


@pytest.mark.parametrize("operation", sorted(APPROVAL_OPERATIONS))
def test_CAP_00_approval_binding_accepts_authorized_operations(operation):
    scope = Scope("platform")
    if operation == "workspace.create":
        scope = Scope("organization", OrganizationId("org-s06"))
    elif operation.startswith("workspace."):
        scope = Scope(
            "workspace", OrganizationId("org-s06"), __import__(
                "eaag_domain.values", fromlist=["WorkspaceId"]
            ).WorkspaceId("ws-s06"),
        )
    elif operation != "organization.create":
        scope = Scope("organization", OrganizationId("org-s06"))
    assert binding(operation=operation, scope=scope).operation == operation


@pytest.mark.parametrize("override", [
    {"operation": "organization.delete"},
    {"approval_id": "Bad Approval"},
    {"intent_id": "Bad Intent"},
    {"actor": OPERATOR},
    {"payload_digest": "short"},
    {"session_digest": "short"},
    {"actor": PrincipalReference("actor-svc", PrincipalType.SERVICE_ACCOUNT)},
    {"issued_at": NOW + timedelta(minutes=5), "expires_at": NOW},
])
def test_CAP_00_approval_binding_rejects_invalid(override):
    with pytest.raises(InvalidValue):
        binding(**override)


def test_CAP_00_approval_binding_scope_derivation():
    org = binding(scope=Scope("organization", OrganizationId("org-s06")))
    assert org.organization_value() == "org-s06" and org.workspace_value() is None
    assert binding().organization_value() is None


def test_CAP_00_payload_digest_exact_sql_encoding():
    expected = hashlib.sha256(b"a\x1f<null>\x1fb").hexdigest()
    assert payload_digest(["a", None, "b"]) == expected


def test_CAP_00_issuer_and_executor_marshal_binding():
    from eaag_persistence.fp005_approval import (
        FP005ApprovalConsumer,
        FP005ApprovalIssuer,
        FP005ManagementExecutionBinding,
    )

    captured = {}

    class Connection:
        def execute(self, statement, params):
            captured["params"] = params
            return self

        def scalar_one(self):
            return True

    FP005ApprovalIssuer(Connection()).issue(binding())
    assert captured["params"]["intent"] == "intent-s06"
    assert captured["params"]["payload_digest"] == DIGEST
    assert captured["params"]["session"] == "b" * 64
    assert captured["params"]["actor_type"] == "human-user"

    with pytest.raises(InvalidValue):
        FP005ApprovalConsumer(Connection()).consume()
    with pytest.raises(InvalidValue):
        FP005ManagementExecutionBinding(Connection()).execute_organization_update(
            binding(operation="organization.create"),
            expected=1, now=NOW, name="n", timezone="UTC", locale="en",
            retention=None, locality=None, request_id="r", event_id="e",
            event_digest=DIGEST,
        )
