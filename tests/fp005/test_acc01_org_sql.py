"""ACC-01-ORG migration, approval binding and source-boundary regressions.

Static/source and fake-transaction checks only; no PostgreSQL, Docker, runtime,
migration, build or dependency action is executed here.
"""

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

from eaag_application.audit.approval_binding import (
    payload_digest,
    workspace_create_hierarchy_payload,
    workspace_create_payload,
)
from eaag_domain.governance import AssignmentInheritanceScope
from eaag_domain.values import (
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    WorkspaceId,
)
from eaag_persistence.acc01_management import PostgreSQLManagementTransaction
from eaag_persistence.acc01_target import DEMO_REVISION

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "deployments/local/acc01/migrations/acc01_003_organization_hierarchy.sql"
MANIFEST = ROOT / "deployments/local/acc01/migration-sources.json"
UPGRADE = ROOT / "scripts/acc01_org_upgrade.py"
FRESH = ROOT / "scripts/acc01_migrate.py"
OPENAPI = ROOT / "packages/contracts/openapi/controlled-organizations.yaml"


def _row(workspace_id, parent_id=None, *, status="active", name=None):
    return {
        "workspace_id": workspace_id,
        "organization_id": "org-a",
        "parent_workspace_id": parent_id,
        "name": name or workspace_id,
        "owner_id": "admin",
        "owner_type": "human-user",
        "status": status,
        "version": 1,
        "created_at": datetime(2026, 12, 19, tzinfo=UTC),
        "updated_at": datetime(2026, 12, 19, tzinfo=UTC),
        "business_timezone": None,
        "policy_refs": [],
    }


def test_additive_migration_preserves_history_and_enforces_hierarchy_boundaries():
    source = MIGRATION.read_text("utf-8")
    assert "ledger IS DISTINCT FROM 'acc01_002'" in source
    assert "ADD COLUMN parent_workspace_id" in source
    assert "FOREIGN KEY (organization_id, parent_workspace_id)" in source
    assert "REFERENCES organization.workspaces(organization_id, workspace_id)" in source
    assert "workspace_parent_not_self" in source
    assert "parent_workspace_id <> workspace_id" in source
    assert "acc01_validate_workspace_parent" in source
    assert "depth_count > 7" in source
    assert "NOT reached_root" in source
    assert "immutable workspace hierarchy" in source
    assert "ADD COLUMN inheritance_scope varchar(32) NOT NULL DEFAULT 'self'" in source
    assert "inheritance_scope IN ('self','descendants','self_and_descendants')" in source
    assert "scope_type='workspace' OR inheritance_scope='self'" in source
    assert "organization.context_membership" in source
    assert "organization.context_workspace_ancestors" in source
    assert "governance.context_roles_scoped" in source
    assert "CREATE OR REPLACE FUNCTION governance.context_roles(" in source
    assert "organization.acc01_workspace_lineage" in source
    assert "governance.acc01_workspace_roles" in source
    assert "governance.fp005_execute_workspace_update" in source
    assert "lineage_ok" in source
    assert "governance.acc01_execute_workspace_create" in source
    assert "p_parent_workspace_id" in source
    assert "organization.acc01_resource_ws_add" in source
    assert "organization.acc01_resource_ws_save" in source
    assert "ancestor_suspended" not in source  # SQL stores stored states; Python maps safe reason
    # Forbidden executable clauses are checked outside SQL line comments; the
    # preservation header may narrate that BYPASSRLS/role membership are excluded.
    code = re.sub(r"--[^\n]*", "", source)
    assert not re.search(r"\bBYPASSRLS\b", code)
    assert "SET ROLE" not in code
    assert "GRANT ALL" not in code
    assert "SECURITY DEFINER" in code
    assert "REVOKE ALL ON FUNCTION" in code
    # No direct tenant/audit table grants to runtime roles were introduced.
    assert not re.search(
        r"GRANT\s+(?:SELECT|INSERT|UPDATE|DELETE|ALL)[^;]*\bTO\s+eaag_s03_identity",
        code, re.S,
    )
    assert not re.search(
        r"GRANT\s+USAGE\s+ON\s+SCHEMA[^;]*\bTO\s+eaag_s03_identity",
        code, re.S,
    )
    # Historical accepted migration bodies are untouched and absent from the new migration.
    for historical in ("acc01_001_runtime_reads.sql", "acc01_002_membership_execute.sql"):
        assert (ROOT / "deployments/local/acc01/migrations" / historical).is_file()
    assert "DROP TABLE" not in code and "TRUNCATE" not in code and "DELETE FROM" not in code


def test_migration_manifest_pins_new_source_and_historical_entries():
    manifest = json.loads(MANIFEST.read_text("utf-8"))
    assert manifest["profile"] == "acc01-demo-v1"
    rows = {row["path"]: row["sha256"] for row in manifest["files"]}
    assert rows["deployments/local/acc01/migrations/acc01_001_runtime_reads.sql"] == (
        "f35da44b2399558cbec0498bf67391644d6f8a39f159d1da012bc7e5e9e06a3f"
    )
    assert rows["deployments/local/acc01/migrations/acc01_002_membership_execute.sql"] == (
        "77f4aa4144c335d4dd66408929c9ea2bc79b1a131dd6e35320e5f28964402486"
    )
    assert rows["deployments/local/acc01/migrations/acc01_003_organization_hierarchy.sql"] == (
        hashlib.sha256(MIGRATION.read_bytes()).hexdigest()
    )
    assert rows["deployments/local/acc01/migrations/acc01_004_workspace_initial_administration.sql"] == (
        hashlib.sha256((MIGRATION.parent / "acc01_004_workspace_initial_administration.sql").read_bytes()).hexdigest()
    )
    assert len(manifest["files"]) == 27
    for row in manifest["files"]:
        path = ROOT / row["path"]
        assert path.is_file(), row["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]


def test_fresh_and_upgrade_paths_are_explicit_guarded_and_pin_acc01_003():
    assert DEMO_REVISION == "acc01_004"
    fresh = FRESH.read_text("utf-8")
    assert "acc01_003_organization_hierarchy.sql" in fresh
    assert "acc01_004_workspace_initial_administration.sql" in fresh
    assert "SET version_num='acc01_002'" in fresh
    assert "SET version_num=:revision" in fresh
    assert "acc01_execute_workspace_create" in fresh
    assert "acc01_workspace_lineage" in fresh
    assert "acc01_workspace_roles" in fresh
    assert "acc01_execute_workspace_create_initial_admin" in fresh
    upgrade = UPGRADE.read_text("utf-8")
    assert 'CONFIRM = "UPGRADE-ACC01-ORG-TASK-OWNED-DEMO"' in upgrade
    assert 'ledger not in (["acc01_002"], ["acc01_003"])' in upgrade
    assert "pg_advisory_xact_lock(310016)" in upgrade
    assert "_preservation_counts" in upgrade
    assert "acc01_target.installation" in upgrade
    assert "productionAllowed" in upgrade
    assert "_verified_sources()" in upgrade
    assert "DROP" not in upgrade and "TRUNCATE" not in upgrade and "DELETE FROM" not in upgrade
    assert "existing hierarchy objects already exist" in upgrade.lower() or "hierarchy objects already exist" in upgrade
    assert "ACC-01-ORG upgrade diagnostic; operation=" in upgrade
    assert "from None" in upgrade


def test_upgrade_failure_diagnostics_are_sanitized_and_bounded():
    import acc01_org_upgrade as upgrade_module

    class DriverFailure(Exception):
        sqlstate = "23514"

        def __str__(self):
            return "PRIVATE SQL password=SECRET connection string"

    line = upgrade_module._failure_diagnostic(
        {"operation": "apply_acc01_004", "transaction": "rolled_back"},
        DriverFailure(),
    )
    assert line == (
        "ACC-01-ORG upgrade diagnostic; operation=apply_acc01_004; "
        "category=invalid_state; sqlstate=23514; transaction=rolled_back"
    )
    assert "PRIVATE" not in line and "SECRET" not in line and "password" not in line
    unknown = upgrade_module._failure_diagnostic(
        {"operation": "PRIVATE VALUE", "transaction": "secret"},
        DriverFailure(),
    )
    assert "operation=unclassified" in unknown
    assert "transaction=not_established" in unknown
    assert "PRIVATE" not in unknown and "secret" not in unknown


def test_approval_payload_binds_parent_link_and_adapter_uses_new_entrypoint():
    old = workspace_create_payload(
        "workspace.create", "org-a", "policy", "ws-a", "Name", None, "[]", "req", "evt",
    )
    with_parent = workspace_create_hierarchy_payload(
        "workspace.create", "org-a", "policy", "ws-a", "parent-a", "Name", None,
        "[]", "req", "evt",
    )
    root = workspace_create_hierarchy_payload(
        "workspace.create", "org-a", "policy", "ws-a", None, "Name", None,
        "[]", "req", "evt",
    )
    assert old != with_parent and old != root and with_parent != root
    assert root == payload_digest([
        "workspace.execution", "workspace.create", "org-a", "policy", "ws-a",
        "<null>", "Name", "<null>", "[]", "req", "evt",
    ])
    approval = (ROOT / "packages/persistence/src/eaag_persistence/fp005_approval.py").read_text("utf-8")
    assert "execute_workspace_create_hierarchy" in approval
    assert "governance.acc01_execute_workspace_create(" in approval
    runtime = (ROOT / "packages/persistence/src/eaag_persistence/acc01_management.py").read_text("utf-8")
    assert "workspace_create_hierarchy_payload" in runtime
    assert '"parent_workspace_id"' in runtime
    assert "workspace.create" in runtime
    resources = (ROOT / "packages/persistence/src/eaag_persistence/fp005_resources.py").read_text("utf-8")
    assert "acc01_resource_ws_add" in resources and "acc01_resource_ws_save" in resources
    # Historical adapter method remains available for historical callers/tests.
    assert "def execute_workspace_create(" in approval


def test_openapi_and_target_verifier_cover_hierarchy_contract():
    contract = OPENAPI.read_text("utf-8")
    for token in (
        "parentId", "effectiveStatus", "blockingReason", "pathRestricted",
        "ancestor_suspended", "ancestor_archived", "hierarchy_invalid",
        "workspace.create", "Create a root or child workspace", "No membership inheritance",
    ):
        assert token in contract
    verifier = (ROOT / "packages/persistence/src/eaag_persistence/acc01_target.py").read_text("utf-8")
    for token in (
        'DEMO_REVISION = "acc01_004"',
        "organization.acc01_organization_status(text,text)",
        "organization.acc01_active_organization_member(text,text)",
        "organization.acc01_workspace_lineage(text,text,text)",
        "governance.acc01_workspace_roles(text,text,text)",
        "governance.acc01_execute_workspace_create(",
        "governance.acc01_execute_workspace_create_initial_admin(",
    ):
        assert token in verifier
    runtime = (ROOT / "apps/control-plane/src/eaag_control_plane/organization_runtime.py").read_text("utf-8")
    for token in (
        "discover_workspace_views", "create_workspace_view", "workspace_representation",
        "parentId", "pathRestricted", "effectiveStatus",
    ):
        assert token in runtime


def test_hierarchy_management_projection_and_lineage_decoder_fail_closed():
    now = datetime(2026, 12, 19, tzinfo=UTC)
    principal = PrincipalReference("admin", PrincipalType.HUMAN_USER)
    tx = PostgreSQLManagementTransaction(
        SimpleNamespace(
            tokens=SimpleNamespace(digest=lambda _: "a" * 64),
            evaluator=SimpleNamespace(),
        ),
        object(),
    )
    tx.now = now
    tx.identity = SimpleNamespace(principal=principal)
    scope = SimpleNamespace(
        kind="workspace", organization_id=OrganizationId("org-a"),
        workspace_id=WorkspaceId("child"),
    )
    roles, assignments = tx._decode_hierarchical_roles([{
        "principal_id": "admin", "principal_type": "human-user",
        "assignment_id": "root-assignment", "assignment_version": 2,
        "role_id": "root-role", "role_name": "Root role", "role_version": 3,
        "permissions": [{
            "id": "workspace.read", "action": "workspace.read", "scope": "workspace",
        }],
        "role_scope_type": "workspace", "role_workspace_id": "root",
        "inheritance_scope": "descendants",
    }], scope, (WorkspaceId("root"),))
    assert roles[0].scope.workspace_id == WorkspaceId("root")
    assert assignments[0].scope.workspace_id == WorkspaceId("root")
    assert assignments[0].inheritance_scope is AssignmentInheritanceScope.DESCENDANTS
    # An unexpected anchor or a non-ancestor anchor is denied.
    for bad_anchor in ("other",):
        try:
            tx._decode_hierarchical_roles([{
                "principal_id": "admin", "principal_type": "human-user",
                "assignment_id": "bad", "assignment_version": 1,
                "role_id": "bad-role", "role_name": "Bad", "role_version": 1,
                "permissions": [{
                    "id": "workspace.read", "action": "workspace.read", "scope": "workspace",
                }],
                "role_scope_type": "workspace", "role_workspace_id": bad_anchor,
                "inheritance_scope": "self",
            }], scope, (WorkspaceId("root"),))
        except Exception as error:
            assert error.__class__.__name__ == "AuthorizationDenied"
        else:
            raise AssertionError("Unexpected anchor was accepted")
    lineage = tx._lineage_from_rows(
        [_row("root"), _row("child", "root")], scope,
    )
    assert lineage.valid and len(lineage.ancestors) == 1
    invalid = tx._lineage_from_rows([_row("child", "root")], scope)
    assert not invalid.valid and invalid.blocking_reason.value == "hierarchy_invalid"
    _ = now
