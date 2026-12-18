"""Checks authoritative register completeness, not execution acceptance."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class AcceptanceRegister(unittest.TestCase):
    def test_exactly_55_distinct_nonempty_ids_without_placeholders(self):
        text = (
            ROOT / "docs/13-development/fp-005-acceptance-criteria.md"
        ).read_text("utf-8")
        rows = dict(re.findall(r"^\| (A\d{2}) \| (.+?) \|$", text, re.M))
        expected = [f"A{i:02}" for i in range(1, 56)]
        self.assertEqual(list(rows), expected)
        self.assertEqual(len(set(rows)), 55)
        self.assertTrue(all(value.strip() for value in rows.values()))
        self.assertNotIn("Unrecovered", text)
        self.assertNotIn("text unavailable", text)
        self.assertNotIn("only the heading", text)


if __name__ == "__main__":
    unittest.main()
