"""Offline R09 contracts only; live PostgreSQL checks run inside Owner Upgrade.

These tests must never be reported as PostgreSQL execution evidence.
"""

import hashlib
import json
from pathlib import Path

import pytest

import acc01_org_pg_regression as regression
from eaag_domain.errors import AuthorizationDenied

ROOT = Path(__file__).resolve().parents[2]
ORIGINALS = (
    ("acc01_003_organization_hierarchy.sql",
     "6bd0c8ca2377351e0b7071c6365527b3527627d8af8bd564c1049df0a5d0366d", 7),
    ("acc01_004_workspace_initial_administration.sql",
     "8ed0ce35c6ec8999bfe34a17a225a0813032b04f8ce060a4a302bbed0bb5f85b", 1),
)


@pytest.mark.parametrize("filename,original,count", ORIGINALS)
def test_only_authorized_casts_differ_from_original_migration(filename, original, count):
    raw = (ROOT / "deployments/local/acc01/migrations" / filename).read_bytes()
    assert raw.count(b"]::varchar[]") == count
    restored = raw.replace(b"]::varchar[]", b"]")
    assert hashlib.sha256(restored).hexdigest() == original
    # The byte-exact reconstruction proves no ACL, signature, predicate or
    # historical migration adjustment was hidden in this SQL correction.


def test_live_regression_is_required_before_and_after_normal_upgrade():
    source = (ROOT / "scripts/acc01-org-owner-validation.ps1").read_text("utf-8")
    upgrade = source.split("function Invoke-Upgrade {", 1)[1].split(
        "function Invoke-Runtime {", 1
    )[0]
    assert upgrade.index("'r09-postgresql-before'") < upgrade.index("'acc01-org-additive-upgrade'")
    assert upgrade.index("'acc01-org-additive-upgrade'") < upgrade.index("'r09-postgresql-after'")
    assert "--baseline" in upgrade
    assert "postgresImageReference" in upgrade and "volumeFacts" in upgrade
    assert "fromRevision -cne 'acc01_002'" in upgrade
    assert "Invoke-Fresh" not in upgrade
    assert regression.TABLES[:6] == (
        ("organization.organizations", ()),
        ("organization.workspaces", ("parent_workspace_id",)),
        ("organization.organization_memberships", ()),
        ("organization.workspace_memberships", ()),
        ("governance.roles", ()),
        ("governance.assignments", ("inheritance_scope",)),
    )


def test_postgresql_probe_is_read_only_sanitized_and_non_skipping():
    source = (ROOT / "scripts/acc01_org_pg_regression.py").read_text("utf-8")
    for token in (
        'observed == "42804"', "begin_nested()", 'cast="::varchar[]"',
        "REPEATABLE READ READ ONLY", "transaction.rollback()",
        "_verified_sources()", "verify_identity", "_preconditions", "_postconditions",
        'state == baseline["snapshot"]', "auditBoundarySha256",
        "rolbypassrls", "pg_auth_members", "pg_policies", "attacl",
    ):
        assert token in source
    for token in ("pytest.skip", "CREATE TABLE", "ALTER TABLE", "SET ROLE", "UPDATE s02_migrations"):
        assert token not in source
    assert 'raise SystemExit("ACC-01-ORG R09 PostgreSQL regression failed closed") from None' in source


def test_after_probe_rejects_missing_or_foreign_baseline_without_returning_values(monkeypatch):
    monkeypatch.setattr(regression, "verify_identity", lambda *args: None)
    with pytest.raises(AuthorizationDenied, match="regression invariant failed"):
        regression.run(None, {"taskId": "task", "clusterId": "cluster"}, "after", {
            "schemaVersion": regression.SCHEMA, "mode": "before", "status": "passed",
            "taskId": "foreign", "clusterId": "cluster",
            "snapshot": {"private": "never output"},
        })


def test_r09_owner_authorization_and_integrity_record():
    record = json.loads((ROOT / "docs/migration-repairs/acc01-org-r09/authorization.json").read_text("utf-8"))
    assert record["authorizationId"] == "ORG-R09-OWNER-AUTH-001"
    assert record["ownerConfirmedUnpublishedAndUnapplied"] is True
    for row in record["migrations"]:
        raw = (ROOT / row["path"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == row["correctedSha256"]
