"""R02 entry-point dependency and contract boundary checks, no protected effects."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_reference_and_coordination_keep_framework_and_adapter_dependencies_out():
    for path in (
        "packages/application/src/eaag_application/reference_data.py",
        "packages/application/src/eaag_application/coordination/organization_management.py",
    ):
        tree = ast.parse((ROOT / path).read_text("utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [name.name for name in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
            else:
                continue
            assert all(not name.startswith((
                "sqlalchemy", "fastapi", "eaag_control_plane", "eaag_persistence",
                "eaag_identity_adapters", "requests", "httpx", "subprocess",
            )) for name in modules)


def test_shared_search_control_is_presentation_only_and_has_accessible_semantics():
    source = (ROOT / "packages/shared-ui/src/components/searchable-select.tsx").read_text("utf-8")
    for forbidden in ("managementRequest", "useSession", "fetch(", "localStorage", "administratorId"):
        assert forbidden not in source
    for required in ('role="combobox"', 'role="listbox"', 'role="option"',
                     "aria-activedescendant", "aria-expanded", 'event.key === "Escape"'):
        assert required in source


def test_reference_and_principal_routes_keep_standard_entry_guards():
    source = (ROOT / "apps/control-plane/src/eaag_control_plane/organization_runtime.py").read_text("utf-8")
    assert 'TIMEZONES = "/api/v1/reference-data/timezones"' in source
    assert 'PRINCIPALS = re.compile' in source
    for required in ("x-principal-id", "x-organization-id", "x-forwarded-", "sec-fetch-site",
                     "principal_match", "service.discover_principals", "service.reference_timezones"):
        assert required in source
    contract = (ROOT / "packages/contracts/openapi/controlled-organizations.yaml").read_text("utf-8")
    assert "/api/v1/reference-data/timezones:" in contract
    assert "/api/v1/organizations/{organizationId}/principals:" in contract
    assert "exact-organization-workspace-create-policy" in contract
    assert "maximum: 25" in contract
    adapter = (ROOT / "packages/persistence/src/eaag_persistence/acc01_management.py").read_text("utf-8")
    assert "FROM identity.principals" not in adapter
    assert "organization.acc01_principal_discovery" in adapter


def test_r02_workflow_never_implies_old_upgrade_or_runtime_in_source_stages():
    source = (ROOT / "scripts/acc01-org-owner-validation.ps1").read_text("utf-8")
    source_stage = source[source.index("function Invoke-SourceContracts"):source.index("function Invoke-MemoryHTTP")]
    assert "test_ux_r02_postgresql.py" in source_stage
    assert "test_ux_r02_boundaries.py" in source_stage
    assert "--require-jsonschema" in source_stage and "--require-openapi" in source_stage
    assert "Invoke-R02Upgrade" not in source_stage
    assert "'R02Parity' { Invoke-R02Upgrade -VerifyOnly }" in source
