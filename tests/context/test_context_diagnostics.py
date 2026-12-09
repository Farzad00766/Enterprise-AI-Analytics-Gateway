"""Offline hostile-data and phase tests; no database connections or test fixtures run."""

import io
import json
import runpy
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from eaag_domain.errors import AuthorizationDenied
from slice051_diagnostics import (
    DiagnosticResult,
    capture_stages,
    exception_facts,
    expected_rejection,
    stage,
)
from sqlalchemy.exc import DBAPIError

MARKER = "synthetic-sensitive-marker-never-export"


class DiagnosticTests(unittest.TestCase):
    def test_preflight_import_does_not_connect_or_read_private_configuration(self):
        path = Path(__file__).resolve().parents[2] / "scripts/diagnose_slice051.py"
        with (
            patch("eaag_persistence.configuration.TestDatabase.engine", side_effect=AssertionError),
            patch.object(Path, "read_text", side_effect=AssertionError),
        ):
            runpy.run_path(str(path), run_name="isolated_diagnostic_import_test")

    def test_nested_exception_messages_parameters_and_driver_details_never_export(self):
        original = RuntimeError(MARKER)
        original.sqlstate = "42501"
        original.diag = SimpleNamespace(message_primary=MARKER, detail=MARKER, context=MARKER)
        driver = DBAPIError(MARKER, {"credential": MARKER}, original)
        try:
            try:
                raise driver
            except DBAPIError:
                raise AuthorizationDenied(MARKER) from None
        except AuthorizationDenied as error:
            facts = exception_facts(error)
        output = json.dumps(facts)
        self.assertNotIn(MARKER, output)
        self.assertEqual(facts["sqlstates"], ["42501"])
        self.assertEqual(facts["productCategory"], "eligibility-rejection")
        self.assertEqual(facts["category"], "insufficient-privilege")

    def test_unknown_exception_class_and_sqlstate_are_not_serialized(self):
        hostile = type(MARKER, (Exception,), {})(MARKER)
        original = RuntimeError(MARKER)
        original.sqlstate = MARKER
        hostile.__context__ = DBAPIError(MARKER, {MARKER: MARKER}, original)
        facts = exception_facts(hostile)
        self.assertNotIn(MARKER, json.dumps(facts))
        self.assertEqual(facts["exceptionClass"], "UnclassifiedException")
        self.assertEqual(facts["sqlstates"], [])

    def test_stages_disabled_by_default_and_unknown_labels_are_suppressed(self):
        with stage(MARKER):
            expected_rejection()
        with capture_stages() as events:
            with stage(MARKER):
                pass
        self.assertNotIn(MARKER, json.dumps(events))
        self.assertEqual(events[0]["stage"], "unclassified-stage")

    def test_nested_stage_capture_is_restored_and_expected_boundary_is_explicit(self):
        with capture_stages() as outer:
            with stage("workspace-setup"):
                with capture_stages() as inner:
                    with stage("context-resolution"):
                        expected_rejection()
        self.assertEqual(len(outer), 2)
        self.assertTrue(any(e.get("expectedRejectionReached") for e in inner))
        self.assertFalse(any(e.get("expectedRejectionReached") for e in outer))

    def test_result_distinguishes_setup_test_teardown_and_cleanup(self):
        for location in ("setup", "test", "teardown", "cleanup"):

            class Synthetic(unittest.TestCase):
                def setUp(self):
                    if self.fail_at == "setup":
                        raise RuntimeError(MARKER)
                    self.addCleanup(self.cleanup)

                def test_case(self):
                    if self.fail_at == "test":
                        raise RuntimeError(MARKER)

                def tearDown(self):
                    if self.fail_at == "teardown":
                        raise RuntimeError(MARKER)

                def cleanup(self):
                    if self.fail_at == "cleanup":
                        raise RuntimeError(MARKER)

            case = Synthetic("test_case")
            case.fail_at = location
            result = DiagnosticResult(io.StringIO(), False, 0, known_ids={case.id()})
            case.run(result)
            self.assertEqual(result.records[0]["phase"], location)
            self.assertNotIn(MARKER, json.dumps(result.records))
            self.assertFalse(result.records[-1]["expectedRejectionReached"])

    def test_subtest_parameters_and_arbitrary_frame_names_never_export(self):
        class Synthetic(unittest.TestCase):
            def test_case(self):
                with self.subTest(secret=MARKER):
                    exec(compile("raise RuntimeError('" + MARKER + "')", MARKER, "exec"))

        case = Synthetic("test_case")
        result = DiagnosticResult(io.StringIO(), False, 0, known_ids={case.id()})
        case.run(result)
        self.assertNotIn(MARKER, json.dumps(result.records))
        self.assertEqual(result.records[0]["testIdentifier"], case.id())

    def test_error_stage_records_only_static_category_and_reraises(self):
        with capture_stages() as events:
            with self.assertRaises(RuntimeError):
                with stage("workspace-setup"):
                    raise RuntimeError(MARKER)
        self.assertNotIn(MARKER, json.dumps(events))
        self.assertEqual(events[-1]["outcome"], "error")

    def test_no_sqlstate_is_invented_for_non_database_errors(self):
        facts = exception_facts(AuthorizationDenied("Scoped context unavailable"))
        self.assertEqual(facts["sqlstates"], [])
        self.assertEqual(facts["capabilities"], [])
