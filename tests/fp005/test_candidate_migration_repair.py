"""Source repair provenance/contract tests. Prepared for Owner, never auto-executed."""

import ast
import hashlib
import json
from pathlib import Path

import pytest
from eaag_domain.errors import AuthorizationDenied

ROOT = Path(__file__).resolve().parents[2]
REPAIR = ROOT / "docs/migration-repairs/fp005_004"
VERSIONS = ROOT / "infrastructure/database/migrations/versions"


def test_unpublished_repair_is_exact_alias_and_no_other_sql_change():
    record = json.loads((REPAIR / "repair-record.json").read_bytes())
    old = (REPAIR / "original.sql").read_bytes()
    new = (VERSIONS / "fp005_004_management_context.sql").read_bytes()
    assert hashlib.sha256(old).hexdigest() == record["sqlBeforeSha256"]
    assert hashlib.sha256(new).hexdigest() == record["sqlAfterSha256"]
    assert old.count(b"SELECT m.organization_id,NULL::varchar\n") == 1
    assert new == old.replace(
        b"SELECT m.organization_id,NULL::varchar\n",
        b"SELECT m.organization_id,NULL::varchar AS workspace_id\n",
        1,
    )


def test_unpublished_repair_preserves_wrapper_and_updates_only_hash_guard():
    old = (REPAIR / "original-wrapper.py.txt").read_bytes()
    new = (VERSIONS / "fp005_004_management_context.py").read_bytes()
    record = json.loads((REPAIR / "repair-record.json").read_bytes())
    assert new == old.replace(
        record["sqlBeforeSha256"].encode("ascii"), record["sqlAfterSha256"].encode("ascii"), 1,
    )
    tree = ast.parse(new)
    values = {
        n.targets[0].id: ast.literal_eval(n.value)
        for n in tree.body if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name)
    }
    assert values["revision"] == "fp005_004"
    assert values["down_revision"] == "fp005_003"
    assert values["branch_labels"] is None and values["depends_on"] is None


def test_candidate_wrapper_rejects_missing_authority_before_get_bind():
    import importlib.util
    from unittest.mock import patch

    spec = importlib.util.spec_from_file_location(
        "candidate_repair_wrapper_test", VERSIONS / "fp005_004_management_context.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with patch.object(module, "context") as context, patch.object(module, "op") as op:
        context.config.attributes = {}
        with pytest.raises(AuthorizationDenied):
            module.upgrade()
        op.get_bind.assert_not_called()
