"""R02 adapter/target/source tests; actual SQL parity is Owner rollback probe."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from eaag_application.coordination.organization_management import Page
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId
from eaag_persistence.acc01_management import PostgreSQLManagementTransaction
from eaag_persistence.acc01_target import DemoTargetVerifier, UX_R02_REVISION
from eaag_persistence.fp005_target import FP005TargetVerifier

ROOT = Path(__file__).resolve().parents[2]


def transaction(value):
    tx = object.__new__(PostgreSQLManagementTransaction)
    tx.finished = tx.closed = False
    tx.idtx = MagicMock()
    tx.idtx.run.return_value.scalar_one.return_value = value
    tx._parameters = lambda scope: {"digest": "synthetic-digest", "org": scope.organization_id.value}
    return tx


def test_postgresql_projection_is_bounded_parameterized_and_minimal():
    value = {"items": [{"principalId": "member-a", "displayName": "Human name"}], "total": 1}
    tx = transaction(value)
    scope = Scope("organization", OrganizationId("org-a"))
    assert tx.principal_candidates(scope, Page(0, 25, "_%")) == (tuple(value["items"]), 1)
    query, parameters = tx.idtx.run.call_args.args
    assert query == "SELECT organization.acc01_principal_discovery(:digest,:org,:search,:offset,:limit)"
    assert parameters == {"digest": "synthetic-digest", "org": "org-a", "search": "_%", "offset": 0, "limit": 25}


@pytest.mark.parametrize("value", [
    None, {"items": [], "total": -1},
    {"items": [], "total": 0, "approvals": []},
    {"items": [{"principalId": "member-a", "displayName": "Name", "approved": True}], "total": 1},
    {"items": [None], "total": 1},
    {"items": [{"principalId": "member-a", "displayName": "Name"}] * 26, "total": 26},
])
def test_postgresql_projection_rejects_untrusted_adapter_shape(value):
    with pytest.raises(DependencyUnavailable):
        transaction(value).principal_candidates(Scope("organization", OrganizationId("org-a")), Page())


def test_timezone_support_fails_closed_for_missing_postgresql_identifier():
    tx = transaction(None)
    tx.idtx.run.return_value.scalars.return_value = ["UTC"]
    tx.require_timezone_support(("UTC",))
    with pytest.raises(DependencyUnavailable):
        tx.require_timezone_support(("UTC", "Asia/Tehran"))


def test_r02_target_requires_read_capability_and_no_public_or_unscoped_access():
    verifier = DemoTargetVerifier(55489, UX_R02_REVISION, "acc01-" + "a" * 32, "123456789")
    connection = MagicMock()
    attestation = SimpleNamespace(one=lambda: (verifier.task_id, verifier.cluster_id))
    allowed = SimpleNamespace(scalar_one=lambda: True)
    denied = SimpleNamespace(scalar_one=lambda: False)
    with patch.object(FP005TargetVerifier, "verify_on"):
        connection.exec_driver_sql.side_effect = [attestation, allowed, denied]
        with pytest.raises(AuthorizationDenied):
            verifier.verify_on(connection)
        connection.exec_driver_sql.side_effect = [attestation, allowed, allowed]
        verifier.verify_on(connection)
    assert "identity.acc01_active_human_summary" in connection.exec_driver_sql.call_args.args[0]
    with pytest.raises(InvalidValue):
        DemoTargetVerifier(55489, "acc01_006", verifier.task_id, verifier.cluster_id)


def test_r02_additive_source_is_pinned_and_historical_identities_are_unchanged():
    record = json.loads((ROOT / "deployments/local/acc01/ux-r02-migration-sources.json").read_text("utf-8"))
    source = (ROOT / record["migration"]["path"]).read_bytes()
    assert hashlib.sha256(source).hexdigest() == record["migration"]["sha256"]
    assert record["predecessor"] == "acc01_004" and record["revision"] == "acc01_005"
    for name, digest in (
        ("acc01_003_organization_hierarchy.sql", "d8c806ecb421fe877709e242ed689cb86efbab91e1e71a9a4d19ebe2afc44067"),
        ("acc01_004_workspace_initial_administration.sql", "4afb9f94420222ef43a3ffbb463119f0905f5707416b785d54809c98672325e0"),
    ):
        assert hashlib.sha256((ROOT / "deployments/local/acc01/migrations" / name).read_bytes()).hexdigest() == digest
    sql = source.decode()
    assert "p_limit NOT BETWEEN 1 AND 25" in sql
    assert "m.organization_id=p_org AND m.status='active'" in sql
    assert "p.principal_type='human-user'" in sql
    assert "position(lower(p_search" in sql
    assert "ORDER BY principal_id COLLATE" in sql
    assert "workspace.create" in sql and "REVOKE ALL ON FUNCTION" in sql
    assert "GRANT ALL" not in sql and "BYPASSRLS" not in sql


def test_owner_parity_probe_is_guarded_rollback_only_and_covers_denials():
    upgrade = (ROOT / "scripts/acc01_org_ux_r02_upgrade.py").read_text("utf-8")
    parity = (ROOT / "scripts/acc01_org_ux_r02_parity.py").read_text("utf-8")
    assert upgrade.index("verify_target(connection, attestation") < upgrade.index("parity = verify_parity(connection)")
    assert "snapshot(connection) == before" in upgrade
    assert "savepoint.rollback()" in parity and ".commit(" not in parity
    assert "SET LOCAL ROLE eaag_s03_identity" in parity
    assert "memory.principal_candidates(scope, page)" in parity
    for required in ("disabled", "revoked", "service-account", "other", "23514", "42501", "timezoneOffsetInstants"):
        assert required in parity
