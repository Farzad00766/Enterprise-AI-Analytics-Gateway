"""Owner-run source/fake-port regression; not live PostgreSQL acceptance."""

import hashlib
import re
from pathlib import Path

import pytest
from sqlalchemy.exc import DBAPIError

from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.repositories import database_call
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from eaag_persistence.acc01_target import DEMO_REVISION

ROOT = Path(__file__).resolve().parents[2]


def test_exact_additive_grant_and_preserved_predecessor():
    sql = (ROOT / "deployments/local/acc01/migrations/acc01_002_membership_execute.sql").read_text()
    body = re.sub(r"--[^\n]*", "", sql)
    assert re.sub(r"\s+", "", body) == (
        "GRANTEXECUTEONFUNCTIONorganization.acc01_membership(text,text,text)"
        "TOeaag_s03_identity;"
    )
    old = ROOT / "deployments/local/acc01/migrations/acc01_001_runtime_reads.sql"
    assert hashlib.sha256(old.read_bytes()).hexdigest() == (
        "f35da44b2399558cbec0498bf67391644d6f8a39f159d1da012bc7e5e9e06a3f"
    )
    assert DEMO_REVISION == "acc01_004"


def test_source_upgrade_guards_fresh_path_and_continuation():
    script = (ROOT / "scripts/acc01-owner-validation.ps1").read_text()
    fresh = (ROOT / "scripts/acc01_migrate.py").read_text()
    upgrade = script.split("function Invoke-MembershipUpgrade {", 1)[1].split(
        "function Invoke-Continue {", 1
    )[0]
    for token in (
        "pg_advisory_xact_lock(310016)", "pg_control_system()",
        "acc01_target.installation", "acc01_001", "acc01_002",
        "membership body rejected", "runtime role rejected",
        "unexpected privilege expansion", "COMMIT;", "ON_ERROR_STOP=1",
    ):
        assert token in upgrade
    assert "acc01_002_membership_execute.sql" in fresh
    assert "acc01_003_organization_hierarchy.sql" in fresh
    assert "acc01_004_workspace_initial_administration.sql" in fresh
    assert "acc01_001_runtime_reads.sql" in fresh
    org_upgrade = (ROOT / "scripts/acc01_org_upgrade.py").read_text()
    for token in (
        "pg_advisory_xact_lock(310016)", "acc01_002", "acc01_003",
        "acc01_004", "preservedCounts",
    ):
        assert token in org_upgrade
    org_workflow = (ROOT / "scripts/acc01-org-owner-validation.ps1").read_text()
    for stage in ("'SourceContracts'", "'Upgrade'", "'Fresh'", "'Runtime'", "'DurableHTTP'", "'Restart'"):
        assert stage in org_workflow
    continuation = script.split("function Invoke-Continue {", 1)[1].split(
        "function Invoke-DurableHTTP {", 1
    )[0]
    assert continuation.index("Invoke-SourceContracts") < continuation.index("Invoke-MembershipUpgrade")
    assert continuation.index("Invoke-MembershipUpgrade") < continuation.index("Ensure-ApplicationRuntime")
    assert "Invoke-DurableHTTP -Resume" in continuation
    assert "Bootstrap rerun is forbidden" in continuation


def test_database_denial_retains_only_safe_sqlstate():
    class DriverError(Exception):
        sqlstate = "42501"

    raw = DBAPIError("PRIVATE SQL", {"private": "SECRET"}, DriverError("SECRET"), False)
    def fail():
        raise raw
    with pytest.raises(AuthorizationDenied) as caught:
        database_call(fail)
    assert safe_sqlstate(caught.value) == "42501"
    assert str(caught.value) == "Database operation denied"
    assert "SECRET" not in repr(caught.value.diagnostic)


def test_readiness_checks_membership_and_discovery_context_is_allowlisted():
    from eaag_persistence.acc01_diagnostics import ALLOWED_OPERATIONS, ALLOWED_OUTCOMES

    assert {"organization.discover", "workspace.discover"} <= ALLOWED_OPERATIONS
    assert "unknown" in ALLOWED_OUTCOMES
    source = (ROOT / "packages/persistence/src/eaag_persistence/acc01_target.py").read_text()
    assert "'organization.acc01_membership(text,text,text)','EXECUTE')" in source
