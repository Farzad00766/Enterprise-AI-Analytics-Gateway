import contextlib
import io
import unittest
from unittest.mock import patch

import run_slice071_handoff as handoff


class SecretHandoffGuards(unittest.TestCase):
    def test_read_only_and_fixture_flags_are_not_interchangeable(self):
        examples = (
            ["--stage", "preflight", "--authorize-fixtures"],
            ["--stage", "focused", "--authorize-read-only"],
            ["--stage", "postgresql", "--authorize-fixtures", "--authorize-read-only"],
            ["--stage", "combined", "--authorize-legacy-fixture-rebuild"],
        )
        for arguments in examples:
            with (
                self.subTest(stage=arguments[1]),
                patch("sys.argv", ["handoff", "--tag", "test", "--previous", "before", *arguments]),
                patch.object(handoff, "read_state") as read_state,
                patch.object(handoff, "selected_tests") as selected,
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as result,
            ):
                handoff.main()
            self.assertEqual(result.exception.code, 2)
            read_state.assert_not_called()
            selected.assert_not_called()

    def test_subset_preservation_detects_equal_counts_with_changed_rows(self):
        baseline = {"audit.events": {"fixture-a": 1}}
        preserved = {"audit.events": {"fixture-a": 1, "fixture-b": 1}}
        self.assertTrue(
            handoff.check_subset(baseline, preserved, allow_reviewed_fixture_rebuild=False)[
                "audit.events"
            ]["preserved"]
        )
        with self.assertRaises(ValueError):
            handoff.check_subset(
                baseline, {"audit.events": {"fixture-b": 1}}, allow_reviewed_fixture_rebuild=True
            )

    def test_only_the_reviewed_five_row_legacy_fixture_rebuild_is_allowed(self):
        name = handoff.PRESERVATION_EXCEPTION
        old, new = {name: {"fixture-a": 5}}, {name: {"fixture-b": 5}}
        with self.assertRaises(ValueError):
            handoff.check_subset(old, new, allow_reviewed_fixture_rebuild=False)
        row = handoff.check_subset(old, new, allow_reviewed_fixture_rebuild=True)[name]
        self.assertFalse(row["preserved"])
        self.assertEqual(row["reviewedFixtureRowsRebuilt"], 5)
        with self.assertRaises(ValueError):
            handoff.check_subset(old, {name: {"fixture-b": 6}}, allow_reviewed_fixture_rebuild=True)
