"""Offline migration lineage/source checks, NOT PostgreSQL execution evidence."""

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class MigrationSource(unittest.TestCase):
    def test_exact_known_predecessor_and_forward_only_new_target_guard(self):
        root = Path(__file__).resolve().parents[2]
        path = root / "infrastructure/database/migrations/versions/fp005_001_workspace_lifecycle.py"
        source = path.read_text("utf-8")
        module = ast.parse(source)
        assignments = {
            node.targets[0].id: ast.literal_eval(node.value)
            for node in module.body if isinstance(node, ast.Assign)
        }
        self.assertEqual(assignments["revision"], "fp005_001")
        self.assertEqual(assignments["down_revision"], "fp005_000")
        self.assertIn("eaag_fp005_controlled", source)
        self.assertIn("eaag-fp005-controlled-synthetic-only-v1", source)
        self.assertIn('revisions != [down_revision]', source)
        downgrade = next(n for n in module.body if isinstance(n, ast.FunctionDef)
                         and n.name == "downgrade")
        self.assertIsInstance(downgrade.body[0], ast.Raise)

    def test_only_workspace_status_constraint_changes_no_data_or_privileges(self):
        root = Path(__file__).resolve().parents[2]
        path = root / (
            "infrastructure/database/migrations/versions/fp005_001_workspace_lifecycle.sql"
        )
        source = path.read_text("utf-8")
        sql = "\n".join(line for line in source.splitlines() if not line.startswith("--"))
        self.assertEqual(sql.count(";"), 2)
        self.assertIn("'active', 'suspended', 'archived'", sql)
        for forbidden in ("UPDATE ", "DELETE ", "TRUNCATE ", "GRANT ", "DISABLE ", "DROP TABLE"):
            self.assertNotIn(forbidden, sql.upper())

    def test_incremental_graph_single_head_and_exact_predecessor(self):
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        script = ScriptDirectory.from_config(
            Config(str(ROOT / "infrastructure/database/migrations/alembic.ini"))
        )
        # Preserve the FP004 wrappers and fork the guarded FP005 baseline at s072_001.
        self.assertEqual(sorted(script.get_heads()), ["fp004_002", "fp005_008"])
        self.assertEqual(script.get_revision("s072_001").down_revision, "s064_001")
        self.assertEqual(script.get_revision("s064_001").down_revision, "s063_001")
        self.assertEqual(script.get_revision("s063_001").down_revision, "s06_001")
        expected = {
            "s02_001": None, "s03_001": "s02_001", "s04_001": "s03_001",
            "s04_002": "s04_001", "s04_003": "s04_002", "s041_001": "s04_003",
            "s041_002": "s041_001", "s041_003": "s041_002", "s051_001": "s041_003",
            "s06_001": "s051_001", "s063_001": "s06_001", "s064_001": "s063_001",
            "s072_001": "s064_001", "fp004_001": "s072_001", "fp004_002": "fp004_001",
            "fp005_000": "s072_001", "fp005_001": "fp005_000", "fp005_002": "fp005_001",
            "fp005_003": "fp005_002", "fp005_004": "fp005_003", "fp005_005": "fp005_004",
            "fp005_006": "fp005_005", "fp005_007": "fp005_006",
            "fp005_008": "fp005_007",
        }
        revisions = list(script.walk_revisions())
        self.assertEqual(len(revisions), len(expected))
        self.assertEqual({r.revision for r in revisions}, set(expected))
        for revision in revisions:
            self.assertEqual(revision.down_revision, expected[revision.revision])
            self.assertEqual(revision.branch_labels, set())
            self.assertIsNone(revision.dependencies)
        self.assertEqual(script.get_bases(), ["s02_001"])
        self.assertEqual(
            {r.revision for r in revisions if r.is_branch_point}, {"s072_001"},
        )