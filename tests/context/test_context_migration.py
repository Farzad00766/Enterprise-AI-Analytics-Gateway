"""Offline migration integrity/privilege intent, not PostgreSQL syntax or grant proof."""

import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "infrastructure/database/migrations/versions/s051_001_context_reads"


class ContextMigrationTests(unittest.TestCase):
    def test_candidate_follows_applied_head_without_new_tables_or_writes(self):
        tree = ast.parse(BASE.with_suffix(".py").read_text())
        assignments = {
            node.targets[0].id: ast.literal_eval(node.value)
            for node in tree.body
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
        }
        self.assertEqual(assignments["revision"], "s051_001")
        self.assertEqual(assignments["down_revision"], "s041_003")
        sql = BASE.with_suffix(".sql").read_text()
        self.assertFalse(
            re.search(
                r"\b(INSERT|UPDATE|DELETE|TRUNCATE|CREATE TABLE|EXECUTE)\b",
                re.sub(r"GRANT EXECUTE", "GRANT_CALL", sql),
                re.IGNORECASE,
            )
        )

    def test_static_owner_public_search_path_and_nested_grant_intent(self):
        sql = BASE.with_suffix(".sql").read_text()
        for signature, owner in (
            ("identity.context_session(text)", "eaag_s051_identity_read"),
            ("organization.context_membership(text,text,text)", "eaag_s051_organization_read"),
            ("governance.context_roles(text,text,text)", "eaag_s051_governance_read"),
        ):
            self.assertIn(f"ALTER FUNCTION {signature} OWNER TO {owner};", sql)
            self.assertIn(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC;", sql)
        self.assertEqual(sql.count("STABLE SECURITY DEFINER SET search_path=pg_catalog"), 3)
        self.assertIn("TO eaag_s051_context,eaag_s051_organization_read;", sql)
        self.assertIn("TO eaag_s051_context,eaag_s051_governance_read;", sql)
        self.assertNotIn("TO eaag_s051_context USING(true)", sql)
        self.assertNotIn("GRANT SELECT ON identity.credentials", sql)
