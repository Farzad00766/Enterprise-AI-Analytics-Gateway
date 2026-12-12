import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import run_slice072_handoff as handoff
from audit_lease_evidence import decode_json, publish_json, reserve
from run_slice0721_offline import (
    BENCHMARK,
    ROOT,
    benchmark_output,
    digest,
    preserve_git_process_configuration,
)


def arguments(stage, **overrides):
    flags = {
        "stage": stage,
        "previous": None if stage == "review" else "previous",
        "tag": "guard-test",
        "authorize_review": stage in handoff.REVIEW,
        "authorize_read_only": stage in handoff.READ | handoff.FIXTURES,
        "authorize_migration": stage in handoff.MIGRATION,
        "authorize_fixtures": stage in handoff.FIXTURES,
        "authorize_legacy_fixture_rebuild": stage in handoff.LEGACY,
        "offline_tag": None,
        "quality_tag": None,
        "foundation_tag": None,
    }
    return SimpleNamespace(**(flags | overrides))


class Slice072HandoffGuardTests(unittest.TestCase):
    def test_child_git_config_override_is_restored_after_test_failure(self):
        key = "GIT_CONFIG_VALUE_0999"
        with patch.dict(os.environ, {key: "synthetic-process-override"}):
            with self.assertRaises(RuntimeError), preserve_git_process_configuration():
                del os.environ[key]
                raise RuntimeError("test process only")
            self.assertEqual(os.environ[key], "synthetic-process-override")

    def test_exact_consent_matrix_for_every_stage(self):
        for stage in handoff.STAGES:
            args = arguments(stage)
            handoff.authorize(args)
            for flag, value in vars(args).items():
                if flag.startswith("authorize_"):
                    with self.subTest(stage=stage, flag=flag), self.assertRaises(ValueError):
                        handoff.authorize(arguments(stage, **{flag: not value}))

    def test_review_dispatch_never_acquires_database_or_calls_mutation(self):
        with (
            patch.object(handoff, "offline_review", return_value={"bound": True}),
            patch.object(handoff, "database") as database,
            patch.object(handoff, "migration") as migrate,
            patch.object(handoff, "execute_tests") as fixtures,
        ):
            result = {}
            handoff.dispatch(arguments("review"), {}, result, None, None)
            self.assertEqual(result, {"bound": True})
        database.assert_not_called()
        migrate.assert_not_called()
        fixtures.assert_not_called()

    def test_preflight_dispatch_cannot_fall_through_to_migration(self):
        with (
            patch.object(handoff, "predecessor", return_value=(ROOT / BENCHMARK, {})),
            patch.object(handoff, "prior", return_value={"revision": "s064_001"}),
            patch.object(
                handoff, "read_database", return_value={"state": {"revision": "s064_001"}}
            ) as read,
            patch.object(handoff, "migration") as migrate,
            patch.object(handoff, "execute_tests") as fixtures,
        ):
            handoff.dispatch(arguments("preflight"), {}, {}, None, None)
            read.assert_called_once_with("s064_001")
        migrate.assert_not_called()
        fixtures.assert_not_called()

    def test_benchmark_output_and_failed_run_never_reach_historical_file(self):
        original = digest(ROOT / BENCHMARK)
        with TemporaryDirectory(dir=ROOT / "docs") as folder:
            scratch = Path(folder)
            with patch.dict(os.environ, {"EAAG_PASSWORD_BENCHMARK_OUTPUT": BENCHMARK}):
                with (
                    self.assertRaisesRegex(RuntimeError, "^injected$"),
                    benchmark_output(scratch) as dest,
                ):
                    self.assertEqual(ROOT / os.environ["EAAG_PASSWORD_BENCHMARK_OUTPUT"], dest)
                    self.assertNotEqual(dest, ROOT / BENCHMARK)
                    dest.write_text('{"complete":true}', encoding="utf-8")
                    raise RuntimeError("injected")
                self.assertEqual(os.environ["EAAG_PASSWORD_BENCHMARK_OUTPUT"], BENCHMARK)
                self.assertEqual(decode_json(dest.read_bytes()), {"complete": True})
                self.assertEqual(list(scratch.glob("*.json")), [])
                with self.assertRaises(ValueError), benchmark_output(scratch):
                    self.fail("Existing benchmark path was accepted")
        self.assertEqual(digest(ROOT / BENCHMARK), original)

    def test_non_overwriting_complete_document_publication(self):
        with TemporaryDirectory(dir=ROOT / "docs") as folder:
            dest = Path(folder) / "run.json"
            with reserve(dest):
                self.assertFalse(dest.exists())
                publish_json(dest, {"completed": True})
            previous = digest(dest)
            with self.assertRaises(FileExistsError), reserve(dest):
                self.fail("Existing evidence was opened for replacement")
            self.assertEqual(digest(dest), previous)
