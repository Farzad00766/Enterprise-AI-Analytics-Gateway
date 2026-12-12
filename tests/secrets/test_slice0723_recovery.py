import json
import unittest
from argparse import Namespace
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager, nullcontext
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import run_slice0723_recovery as recovery
import slice0723_race as race
import validate_foundation as foundation
from audit_lease_evidence import publish_json
from eaag_application.audit.ports import AdmissionStatus
from jsonschema import Draft202012Validator
from run_slice072_handoff import predecessor
from run_slice0721_offline import run_population
from run_slice0723_offline import ROOT, digest, verify_inputs
from sqlalchemy.exc import DBAPIError


class DriverError(Exception):
    sqlstate = "42501"


def db_error():
    return DBAPIError("PRIVATE_SQL", {"tenant": "PRIVATE_ID"}, DriverError("PRIVATE_DETAIL"))


class RaceDiagnosticsTests(unittest.TestCase):
    def test_foundation_checks_preserved_investigation_line_citation_bounds(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source.md"
            target = root / "target.md"
            target.write_text("# Heading\nEvidence\n", encoding="utf-8")
            source.write_text(
                "[Valid](target.md#L2)\n[Out of bounds](target.md#L3)\n"
                "[Malformed](target.md#L02)\n[Heading](target.md#heading)",
                encoding="utf-8",
            )
            with (
                patch.object(foundation, "ROOT", root),
                patch.object(foundation, "ERRORS", []) as errors,
                patch.object(foundation, "COUNTS", {}),
            ):
                foundation.validate_links([source])
                self.assertEqual(len(errors), 2)
                self.assertTrue(errors[0].endswith("target.md#L3"))
                self.assertTrue(errors[1].endswith("target.md#L02"))

    def test_population_publishes_case_phase_under_closed_diagnostics_schema(self):
        class Case(unittest.TestCase):
            def id(self):
                return race.TEST

            def runTest(self):
                with race.boundary("seed"):
                    raise db_error()

        diagnostic = race.RaceDiagnostics()
        with diagnostic.activate():
            result = run_population([Case()], race_diagnostics=diagnostic)
        self.assertEqual(result["errors"], 1)
        snapshot = diagnostic.snapshot()
        self.assertEqual(snapshot["testErrors"][0]["phase"], "test")
        schema = json.loads((ROOT / "docs/slice-07-2-3-race-diagnostics.schema.json").read_bytes())
        validator = Draft202012Validator(schema)
        validator.check_schema(schema)
        validator.validate(snapshot)
        snapshot["facts"]["backendPid"] = 12345
        self.assertFalse(validator.is_valid(snapshot))

    def test_exception_facts_publish_only_allowlisted_category_and_state(self):
        error = db_error()
        facts = race.classify(error)
        self.assertEqual(facts["sqlstates"], ["42501"])
        self.assertEqual(facts["category"], "insufficient-privilege")
        self.assertNotIn("PRIVATE", json.dumps(facts))

    def test_missing_and_unsupported_diagnostics_never_become_observed_values(self):
        error = db_error()
        error.orig.sqlstate = "PRIVATE_INVALID"
        self.assertEqual(race.classify(error)["sqlstates"], [])
        self.assertEqual(race.RaceDiagnostics().snapshot()["facts"], {})
        self.assertEqual(race.classify(RuntimeError("PRIVATE"))["sourceFrames"], [])

    def test_rejects_sensitive_or_unrecognized_fact_content(self):
        diagnostic = race.RaceDiagnostics()
        for name, value in (
            ("backendPid", 18283),
            ("waitVisible", "postgresql://PRIVATE"),
            ("dispatchOutcome", "PRIVATE"),
            ("participantsIdentified", 1),
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                diagnostic.fact(name, value)
        self.assertEqual(diagnostic.snapshot()["facts"], {})

    def test_poll_timeout_is_distinct_from_observer_query_failure(self):
        observer = Mock()
        observer.begin.return_value = nullcontext()
        observer.execute.return_value.one.return_value = (False, False, False, False)
        diagnostics = race.RaceDiagnostics()

        def timeout(check):
            self.assertIsNone(check())
            raise race.HarnessFailure("PRIVATE")

        with diagnostics.activate(), patch.object(race, "poll", side_effect=timeout):
            with self.assertRaises(race.HarnessFailure):
                race.observe(observer, 1, lambda: 2, "PRIVATE_TENANT")
        self.assertEqual(diagnostics.events[-1]["outcome"], "timeout")
        observer.execute.side_effect = db_error()
        with diagnostics.activate(), patch.object(race, "poll", side_effect=lambda check: check()):
            with self.assertRaises(DBAPIError):
                race.observe(observer, 1, lambda: 2, "PRIVATE_TENANT")
        self.assertEqual(
            [(e["boundary"], e["outcome"]) for e in diagnostics.events[-2:]],
            [("observer-query", "error"), ("poll", "error")],
        )
        self.assertNotIn("PRIVATE", json.dumps(diagnostics.snapshot()))

    def test_unrelated_legacy_wait_cannot_certify_exact_observation(self):
        observer = Mock()
        observer.begin.return_value = nullcontext()
        # A legacy wait is visible, but the exact blocking relationship is absent.
        observer.execute.return_value.one.return_value = (True, True, True, False)
        diagnostics = race.RaceDiagnostics()

        def timeout(check):
            self.assertIsNone(check())
            raise race.HarnessFailure("PRIVATE")

        with diagnostics.activate(), patch.object(race, "poll", side_effect=timeout):
            with self.assertRaises(race.HarnessFailure):
                race.observe(observer, 1, lambda: 2, "PRIVATE_TENANT")
        self.assertIs(diagnostics.facts["expectedAdvisoryLock"], True)
        self.assertIs(diagnostics.facts["exactBlockingRelationship"], False)
        self.assertEqual(diagnostics.facts["observationOutcome"], "timeout")
        self.assertIsNone(diagnostics.snapshot()["exactWitness"])

    def test_worker_context_is_explicit_and_resets_after_error(self):
        diagnostic = race.RaceDiagnostics()
        second = race.RaceDiagnostics()
        with diagnostic.activate():
            action = race.admission_worker(Mock(side_effect=db_error()))
        with second.activate(), ThreadPoolExecutor(1) as pool:
            with self.assertRaises(DBAPIError):
                pool.submit(action).result()
            pool.submit(race.reporting, "fact", "waitVisible", True).result()
        self.assertEqual(diagnostic.events[-1]["boundary"], "worker")
        self.assertEqual(diagnostic.events[-1]["outcome"], "error")
        self.assertEqual(second.snapshot()["events"], [])
        self.assertEqual(diagnostic.snapshot()["facts"], {})
        with second.activate(), ThreadPoolExecutor(1) as pool:
            action = race.admission_worker(lambda: AdmissionStatus.BLOCKED)
            self.assertIs(pool.submit(action).result(), AdmissionStatus.BLOCKED)
        self.assertEqual(second.snapshot()["facts"]["admissionStatus"], "integrity-blocked")

    def test_secondary_cleanup_and_diagnostic_errors_do_not_replace_primary(self):
        primary = RuntimeError("PRIVATE_PRIMARY")
        diagnostic = race.RaceDiagnostics()

        @contextmanager
        def broken_cleanup():
            try:
                yield None
            finally:
                raise db_error()

        with diagnostic.activate(), self.assertRaises(RuntimeError) as caught:
            with race.dispatch_transaction(broken_cleanup()):
                raise primary
        self.assertIs(caught.exception, primary)
        self.assertEqual(diagnostic.facts["dispatchOutcome"], "unknown")
        with diagnostic.activate(), patch.object(diagnostic, "record", side_effect=db_error()):
            with self.assertRaises(RuntimeError) as caught:
                with race.boundary("observer"):
                    raise primary
        self.assertIs(caught.exception, primary)

    def test_observation_records_correlated_per_sample_evidence_and_outcome(self):
        observer = Mock()
        observer.begin.return_value = nullcontext()
        observer.execute.return_value.one.return_value = (True, True, True, True)
        diagnostics = race.RaceDiagnostics()
        with diagnostics.activate(), patch.object(race, "poll", side_effect=lambda check: check()):
            race.observe(observer, 1, lambda: 2, "PRIVATE_TENANT")
        snap = diagnostics.snapshot()
        self.assertEqual(snap["facts"]["observationOutcome"], "completed")
        self.assertIs(snap["facts"]["legacyWaitObserved"], True)
        self.assertIs(snap["facts"]["exactBlockingObserved"], True)
        self.assertIs(snap["facts"]["advisoryKeyObserved"], True)
        self.assertIs(snap["facts"]["waitVisibleObserved"], True)
        self.assertEqual(snap["sampleCount"], 1)
        self.assertEqual(len(snap["samples"]), 1)
        self.assertIs(snap["samples"][0]["exactBlocking"], True)
        self.assertIs(snap["samples"][0]["advisoryKey"], True)
        self.assertIn("pollElapsedMs", snap["facts"])

    def test_masked_legacy_wait_preserves_exact_lock_observations(self):
        observer = Mock()
        observer.begin.return_value = nullcontext()
        # Legacy wait is masked (False), but the exact blocking relationship is established.
        observer.execute.return_value.one.return_value = (False, True, True, True)
        diagnostics = race.RaceDiagnostics()
        with diagnostics.activate(), patch.object(race, "poll", side_effect=lambda check: check()):
            race.observe(observer, 1, lambda: 2, "PRIVATE_TENANT")
        snap = diagnostics.snapshot()
        # The exact blocking relationship completes the observation despite the masked legacy
        # predicate and masked wait visibility.
        self.assertEqual(snap["facts"]["observationOutcome"], "completed")
        self.assertIs(snap["facts"]["exactBlockingObserved"], True)
        self.assertIs(snap["facts"]["advisoryKeyObserved"], True)
        self.assertNotIn("legacyWaitObserved", snap["facts"])
        self.assertIsNotNone(snap["exactWitness"])
        self.assertIs(snap["exactWitness"]["legacyWait"], False)
        self.assertIs(snap["exactWitness"]["exactBlocking"], True)

    def test_exact_observation_is_not_fabricated_from_separate_samples(self):
        observer = Mock()
        observer.begin.return_value = nullcontext()
        outcomes = iter([(False, True, True, False), (True, True, False, True)])
        observer.execute.return_value.one.side_effect = lambda: next(outcomes)
        diagnostics = race.RaceDiagnostics()

        def multi(check):
            self.assertIsNone(check())  # sample 1: advisory key, no exact blocking
            self.assertIsNone(check())  # sample 2: exact blocking, no advisory key
            raise race.HarnessFailure("PRIVATE")

        with diagnostics.activate(), patch.object(race, "poll", side_effect=multi):
            with self.assertRaises(race.HarnessFailure):
                race.observe(observer, 1, lambda: 2, "PRIVATE_TENANT")
        snap = diagnostics.snapshot()
        # Monotonic ever-observed facts are true, but from different samples.
        self.assertIs(snap["facts"]["advisoryKeyObserved"], True)
        self.assertIs(snap["facts"]["exactBlockingObserved"], True)
        # No single sample combined them, so no exact observation was fabricated and the
        # observation timed out rather than completing.
        self.assertEqual(snap["facts"]["observationOutcome"], "timeout")
        self.assertIsNone(snap["exactWitness"])
        self.assertEqual(len(snap["samples"]), 2)
        self.assertIs(snap["samples"][0]["advisoryKey"], True)
        self.assertIs(snap["samples"][0]["exactBlocking"], False)
        self.assertIs(snap["samples"][1]["advisoryKey"], False)
        self.assertIs(snap["samples"][1]["exactBlocking"], True)

    def test_exact_witness_retained_beyond_sample_limit(self):
        diagnostic = race.RaceDiagnostics()
        for _ in range(race.SAMPLE_LIMIT + 7):
            diagnostic.sample(False, True, True, True, False)
        # The exact correlated observation occurs at sample ordinal 40, beyond the limit.
        diagnostic.sample(False, True, True, True, True)
        snap = diagnostic.snapshot()
        self.assertEqual(snap["sampleCount"], race.SAMPLE_LIMIT + 8)
        self.assertEqual(len(snap["samples"]), race.SAMPLE_LIMIT)
        self.assertIsNotNone(snap["exactWitness"])
        self.assertEqual(snap["exactWitness"]["ordinal"], race.SAMPLE_LIMIT + 8)
        self.assertIs(snap["exactWitness"]["exactBlocking"], True)
        self.assertIs(snap["exactWitness"]["advisoryKey"], True)
        self.assertIs(snap["exactWitness"]["legacyWait"], False)
        # The exact witness is not among the first 32 retained samples.
        self.assertTrue(all(sample["exactBlocking"] is False for sample in snap["samples"]))

    def test_terminal_witness_retained_beyond_sample_limit(self):
        diagnostic = race.RaceDiagnostics()
        for index in range(race.SAMPLE_LIMIT + 18):
            diagnostic.sample(False, True, True, True, index % 2 == 0)
        snap = diagnostic.snapshot()
        self.assertEqual(snap["sampleCount"], race.SAMPLE_LIMIT + 18)
        self.assertEqual(len(snap["samples"]), race.SAMPLE_LIMIT)
        self.assertIsNotNone(snap["terminalWitness"])
        self.assertEqual(snap["terminalWitness"]["ordinal"], race.SAMPLE_LIMIT + 18)
        self.assertIs(snap["terminalWitness"]["exactBlocking"], (race.SAMPLE_LIMIT + 17) % 2 == 0)

    def test_exact_witness_requires_single_sample_correlation(self):
        diagnostic = race.RaceDiagnostics()
        diagnostic.sample(False, True, True, True, False)  # advisory key, no exact blocking
        diagnostic.sample(False, True, True, False, True)  # exact blocking, no advisory key
        snap = diagnostic.snapshot()
        self.assertIsNone(snap["exactWitness"])
        self.assertIsNotNone(snap["terminalWitness"])
        self.assertEqual(snap["terminalWitness"]["ordinal"], 2)
        self.assertIs(snap["facts"]["advisoryKeyObserved"], True)
        self.assertIs(snap["facts"]["exactBlockingObserved"], True)

    def test_incorrect_advisory_key_cannot_complete_observation(self):
        observer = Mock()
        observer.begin.return_value = nullcontext()
        # Blocking edge present, but the advisory key does not match the expected organization.
        observer.execute.return_value.one.return_value = (True, True, False, True)
        diagnostics = race.RaceDiagnostics()

        def timeout(check):
            self.assertIsNone(check())
            raise race.HarnessFailure("PRIVATE")

        with diagnostics.activate(), patch.object(race, "poll", side_effect=timeout):
            with self.assertRaises(race.HarnessFailure):
                race.observe(observer, 1, lambda: 2, "PRIVATE_TENANT")
        self.assertEqual(diagnostics.facts["observationOutcome"], "timeout")
        self.assertIsNone(diagnostics.snapshot()["exactWitness"])

    def test_missing_participant_identification_fails_closed(self):
        observer = Mock()
        observer.begin.return_value = nullcontext()
        observer.execute.return_value.one.return_value = (True, True, True, True)
        diagnostics = race.RaceDiagnostics()

        def timeout(check):
            self.assertIsNone(check())
            raise race.HarnessFailure("PRIVATE")

        with diagnostics.activate(), patch.object(race, "poll", side_effect=timeout):
            with self.assertRaises(race.HarnessFailure):
                race.observe(observer, 1, lambda: None, "PRIVATE_TENANT")
        self.assertEqual(diagnostics.facts["observationOutcome"], "timeout")
        self.assertIsNone(diagnostics.snapshot()["exactWitness"])

    def test_committed_latch_proof_requires_completed_exact_observation(self):
        required = recovery.REQUIRED_RACE_FACTS
        # The complete accepted proof.
        self.assertFalse(any(required.get(key) != value for key, value in required.items()))
        # A rolled-back dispatch with a confirmed contender cannot satisfy the proof.
        rolled_back = {**required, "dispatchOutcome": "rolled-back", "admissionStatus": "confirmed"}
        self.assertTrue(any(rolled_back.get(key) != value for key, value in required.items()))
        # A completed observation is mandatory; a timeout cannot satisfy the proof.
        timed_out = {**required, "observationOutcome": "timeout"}
        self.assertTrue(any(timed_out.get(key) != value for key, value in required.items()))
        # waitVisible is no longer a completion requirement.
        self.assertNotIn("waitVisible", required)

    def test_race_diagnostics_schema_accepts_durable_latch_proof(self):
        schema = json.loads((ROOT / "docs/slice-07-2-3-race-diagnostics.schema.json").read_bytes())
        validator = Draft202012Validator(schema)
        diagnostic = race.RaceDiagnostics()
        for name in (
            "seed",
            "latch",
            "dispatch",
            "durable-latch",
            "blocked-assertion",
            "candidate-absence",
            "unrelated-scope",
        ):
            diagnostic.record(name, "entered")
            diagnostic.record(name, "completed")
        for name, value in recovery.REQUIRED_RACE_FACTS.items():
            diagnostic.fact(name, value)
        snapshot = diagnostic.snapshot()
        validator.validate(snapshot)
        self.assertIn("durable-latch", {event["boundary"] for event in snapshot["events"]})
        # An unknown boundary remains rejected by the closed schema.
        snapshot["events"].append({"boundary": "unknown-boundary", "outcome": "entered"})
        self.assertFalse(validator.is_valid(snapshot))

    def test_race_acceptance_requires_completed_durable_latch(self):
        facts = dict(recovery.REQUIRED_RACE_FACTS)
        # Otherwise successful facts without completed durable-latch evidence are rejected.
        self.assertFalse(recovery.race_acceptance({"facts": facts, "testErrors": [], "events": []}))
        # Entered but not completed is rejected.
        self.assertFalse(
            recovery.race_acceptance(
                {
                    "facts": facts,
                    "testErrors": [],
                    "events": [{"boundary": "durable-latch", "outcome": "entered"}],
                }
            )
        )
        # Entered then completed is accepted.
        self.assertTrue(
            recovery.race_acceptance(
                {
                    "facts": facts,
                    "testErrors": [],
                    "events": [
                        {"boundary": "durable-latch", "outcome": "entered"},
                        {"boundary": "durable-latch", "outcome": "completed"},
                    ],
                }
            )
        )
        # A failed durable-latch outcome is rejected.
        self.assertFalse(
            recovery.race_acceptance(
                {
                    "facts": facts,
                    "testErrors": [],
                    "events": [
                        {"boundary": "durable-latch", "outcome": "entered"},
                        {"boundary": "durable-latch", "outcome": "error"},
                    ],
                }
            )
        )
        # A reversed sequence (completed before entered) is rejected.
        self.assertFalse(
            recovery.race_acceptance(
                {
                    "facts": facts,
                    "testErrors": [],
                    "events": [
                        {"boundary": "durable-latch", "outcome": "completed"},
                        {"boundary": "durable-latch", "outcome": "entered"},
                    ],
                }
            )
        )
        # The guard itself requires entered before completed.
        self.assertFalse(
            recovery.completed_durable_latch(
                {
                    "events": [
                        {"boundary": "durable-latch", "outcome": "completed"},
                        {"boundary": "durable-latch", "outcome": "entered"},
                    ]
                }
            )
        )


class RecoveryTests(unittest.TestCase):
    def no_effect_flags(self):
        return dict.fromkeys(
            (
                "attemptStarted",
                "postgresqlTestsExecuted",
                "migrationExecuted",
                "productionExecuted",
                "attributionAccepted",
                "stage08Authorized",
            ),
            False,
        )

    @classmethod
    def setUpClass(cls):
        cls.prechange, cls.sources = verify_inputs()
        cls.baseline, cls.before, cls.after = recovery.original_chain(cls.prechange)
        cls.approved = recovery.canonical_sha(cls.sources)
        # The latest retained endpoint: the v723-attempt01 after-state, which adds commitments
        # on top of the retained v722-attr after-state (= the continuation before-state).
        cls.v723_after = deepcopy(cls.after)
        cls.v723_after["v2AuditCommitments"] = {
            **cls.after["v2AuditCommitments"],
            "second-attempt-commitment": 1,
        }
        cls.continuation_bindings = {
            "review": {"tag": "v723-review", "sha256": recovery.V723_REVIEW_SHA},
            "assessment": {"tag": "v723-assess", "sha256": recovery.V723_ASSESS_SHA},
            "checkpoint": {"tag": "v723-checkpoint", "sha256": recovery.V723_CHECKPOINT_SHA},
            "failedAttempt": {"tag": "v723-attempt01", "sha256": recovery.V723_FAILED_SHA},
        }

    def mock_continuation(self):
        return patch.object(
            recovery,
            "continuation_chain",
            return_value=(self.baseline, self.after, self.v723_after, self.continuation_bindings),
        )

    def args(self, stage, **details):
        review, read, owner, fixtures = recovery.CONSENT[stage]
        args = {
            "stage": stage,
            "tag": "attempt1" if stage == "attempt" else stage,
            "reviewed_source_sha": self.approved,
            "review_tag": None if stage == "review" else "review",
            "review_sha": None if stage == "review" else "0" * 64,
            "previous": None,
            "previous_sha": None,
            "attempt_tag": None,
            "authorize_review": review,
            "authorize_read_only": read,
            "authorize_architecture_owner": owner,
            "authorize_fixtures": fixtures,
            "offline_tag": "candidate01",
            "quality_tag": "candidate01",
            "foundation_tag": "candidate01",
        }
        return Namespace(**(args | details))

    def review_data(self):
        return {
            "offlineIds": self.prechange["offlineIds"],
            "postgresqlIds": self.prechange["postgresqlIds"],
            "offlineEvidence": {"offline": {"sha256": "a" * 64}},
        }

    def test_original_failure_cannot_be_a_normal_predecessor(self):
        predecessor("v722-noop", "ledger-noop", self.prechange["originalSources"])
        with self.assertRaisesRegex(ValueError, "unreviewed-predecessor"):
            predecessor("v722-attr", "attribution", self.prechange["originalSources"])

    def test_read_only_dispatch_uses_no_fixture_consent_or_executor(self):
        with (
            patch.object(recovery, "offline_review", return_value=self.review_data()),
            patch.object(recovery, "bound_review", return_value={}),
            self.mock_continuation(),
            patch.object(recovery, "read_database", return_value=self.v723_after) as read,
            patch.object(recovery, "fixture_stage") as fixtures,
        ):
            result = {}
            recovery.dispatch(self.args("review"), result, None, None)
            read.assert_not_called()
            fixtures.assert_not_called()
            self.assertIs(result["failedStagePassed"], False)
            # The offline review binds the latest failed endpoint through the continuation.
            self.assertEqual(result["continuation"], self.continuation_bindings)
            self.assertEqual(result["failedAfterSha256"], recovery.canonical_sha(self.v723_after))
            recovery.dispatch(self.args("assess"), result, None, None)
            read.assert_called_once_with(recovery.AFTER)
            fixtures.assert_not_called()
            self.assertEqual(result["observedSha256"], recovery.canonical_sha(self.v723_after))
            self.assertEqual(result["review"], {"tag": "review", "sha256": "0" * 64})

    def test_recovery_rejects_source_mismatch_before_reading(self):
        with patch.object(recovery, "read_database") as read:
            with self.assertRaisesRegex(ValueError, "reviewed-source"):
                recovery.dispatch(self.args("assess", reviewed_source_sha="0" * 64), {}, None, None)
        read.assert_not_called()

    def test_assessment_rejects_unrelated_drift_and_actor_commitment_changes(self):
        for field in ("compatibleSnapshot", "v2AuditCommitments"):
            with self.subTest(field=field):
                changed = deepcopy(self.after)
                changed[field]["unreviewed"] = 1
                with self.assertRaisesRegex(ValueError, "state-drift"):
                    recovery.check_retained(self.after, changed, self.baseline, self.before)
        with self.assertRaisesRegex(ValueError, "state-drift"):
            recovery.check_retained(self.after, None, self.baseline, self.before)

    def test_assessment_cannot_drop_predecessor_historical_or_actor_rows(self):
        for field, key in (
            ("rowCommitments", "audit.events"),
            ("v2AuditCommitments", "actor-commitment"),
        ):
            prior = deepcopy(self.before)
            if field == "v2AuditCommitments":
                prior[field][key] = 1
            else:
                prior[field][key]["unmatched-commitment"] = 1
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "record-digest"):
                recovery.check_retained(self.after, self.after, self.baseline, prior)

    def test_consent_rejects_extra_fixture_authority_and_missing_owner_authority(self):
        for stage, overrides in (
            ("assess", {"authorize_fixtures": True}),
            ("attempt", {"authorize_architecture_owner": False}),
            ("approve", {"authorize_read_only": True}),
        ):
            with self.subTest(stage=stage), self.assertRaisesRegex(ValueError, "authorization"):
                recovery.authorize(self.args(stage, **overrides))

    def test_checkpoint_binds_source_failed_status_assessment_and_one_attempt(self):
        with (
            TemporaryDirectory(dir=ROOT / "docs") as folder,
            patch.object(recovery, "offline_review", return_value=self.review_data()),
            patch.object(recovery, "bound_review", return_value={}),
            self.mock_continuation(),
            patch.object(recovery, "read_database", return_value=self.v723_after) as read,
            patch.object(recovery, "fixture_stage") as fixtures,
        ):
            local = Path(folder)
            (local / "docs").mkdir()
            with (
                patch.object(
                    recovery,
                    "original_chain",
                    return_value=(self.baseline, self.before, self.after),
                ),
                patch.object(recovery, "ROOT", local),
            ):
                assessment = {}
                recovery.dispatch(self.args("assess"), assessment, None, None)
                assessment.update(
                    kind="read-only-assessment",
                    stage="assess",
                    tag="assess",
                    passed=True,
                    exitCode=0,
                    fixtureExecutionAuthorized=False,
                    postgresqlAccessed=True,
                    **self.no_effect_flags(),
                )
                path = recovery.evidence_path("assess", "assess")
                publish_json(path, assessment)
                approve_args = self.args(
                    "approve", previous="assess", previous_sha=digest(path), attempt_tag="attempt1"
                )
                checkpoint = {}
                recovery.dispatch(approve_args, checkpoint, None, None)
                self.assertIs(checkpoint["failedStagePassed"], False)
                self.assertEqual(checkpoint["originalSources"], self.prechange["originalSources"])
                self.assertEqual(checkpoint["sources"], self.sources)
                checkpoint.update(
                    kind="recovery-checkpoint",
                    stage="approve",
                    tag="approve",
                    passed=True,
                    exitCode=0,
                    fixtureExecutionAuthorized=False,
                    postgresqlAccessed=False,
                    **self.no_effect_flags(),
                )
                approval_path = recovery.evidence_path("approve", "approve")
                publish_json(approval_path, checkpoint)
                self.assertEqual(read.call_count, 1)
                fixtures.assert_not_called()
                attempt = self.args(
                    "attempt", previous="approve", previous_sha=digest(approval_path)
                )
                wrong = self.args(
                    "attempt", previous="approve", previous_sha=digest(approval_path), tag="other"
                )
                with self.assertRaisesRegex(ValueError, "attempt"):
                    recovery.dispatch(wrong, {}, None, None)
                fixtures.side_effect = RuntimeError("controlled failure")
                with self.assertRaisesRegex(RuntimeError, "controlled failure"):
                    recovery.dispatch(attempt, {}, None, None)
                with self.assertRaises(FileExistsError):
                    recovery.dispatch(attempt, {}, None, None)
                with self.assertRaisesRegex(ValueError, "already-used"):
                    recovery.dispatch(approve_args, {}, None, None)
                fixtures.assert_called_once()

    def test_bound_evidence_rejects_unavailable_or_tampered_assessment(self):
        with TemporaryDirectory(dir=ROOT / "docs") as folder:
            path = Path(folder) / "assessment.json"
            publish_json(
                path,
                {
                    "kind": "read-only-assessment",
                    "stage": "assess",
                    "tag": "missing",
                    "passed": False,
                    "exitCode": 1,
                },
            )
            with patch.object(recovery, "evidence_path", return_value=path):
                with self.assertRaisesRegex(ValueError, "unapproved-recovery-evidence"):
                    recovery.bound_evidence("assess", "missing", digest(path), {})
                with self.assertRaisesRegex(ValueError, "approved-recovery-evidence-drift"):
                    recovery.bound_evidence("assess", "missing", "0" * 64, {})

    def test_authorize_requires_review_predecessor_for_assessment(self):
        with self.assertRaisesRegex(ValueError, "review-predecessor"):
            recovery.authorize(self.args("assess", review_tag=None, review_sha=None))
        with self.assertRaisesRegex(ValueError, "review-predecessor"):
            recovery.authorize(self.args("assess", review_sha=None))
        with self.assertRaisesRegex(ValueError, "review-predecessor"):
            recovery.authorize(self.args("attempt", review_tag=None, review_sha=None))
        # The review stage itself never requires a review predecessor.
        recovery.authorize(self.args("review", review_tag=None, review_sha=None))

    def test_bound_review_rejects_failed_and_mismatched_review(self):
        context = {
            "acceptedAndFailedChain": self.prechange["chain"],
            "originalSources": self.prechange["originalSources"],
            "sources": self.sources,
            "approvedSourceSha256": self.approved,
            "offlineEvidence": self.review_data()["offlineEvidence"],
            "failedStagePassed": False,
            "failedBeforeSha256": recovery.canonical_sha(self.before),
            "failedAfterSha256": recovery.canonical_sha(self.after),
        }
        base = dict(
            kind="offline-review",
            stage="review",
            passed=True,
            exitCode=0,
            postgresqlAccessed=False,
            fixtureExecutionAuthorized=False,
            attemptStarted=False,
            postgresqlTestsExecuted=False,
            migrationExecuted=False,
            productionExecuted=False,
            attributionAccepted=False,
            stage08Authorized=False,
        )
        with TemporaryDirectory(dir=ROOT / "docs") as folder:
            local = Path(folder)
            (local / "docs").mkdir()
            with patch.object(recovery, "ROOT", local):
                failed = {**base, **context, "tag": "failed", "passed": False, "exitCode": 1}
                failed_path = recovery.evidence_path("review", "failed")
                publish_json(failed_path, failed)
                with self.assertRaisesRegex(ValueError, "review"):
                    recovery.bound_review("failed", digest(failed_path), context)
                mismatched = {**base, **context, "tag": "mismatched", "sources": {}}
                mismatched_path = recovery.evidence_path("review", "mismatched")
                publish_json(mismatched_path, mismatched)
                with self.assertRaisesRegex(ValueError, "review"):
                    recovery.bound_review("mismatched", digest(mismatched_path), context)
                valid = {**base, **context, "tag": "valid"}
                valid_path = recovery.evidence_path("review", "valid")
                publish_json(valid_path, valid)
                self.assertEqual(
                    recovery.bound_review("valid", digest(valid_path), context)["tag"], "valid"
                )

    def test_unapproved_review_predecessor_prevents_database_access(self):
        with (
            patch.object(recovery, "offline_review", return_value=self.review_data()),
            patch.object(
                recovery, "bound_review", side_effect=ValueError("unapproved-recovery-review")
            ),
            patch.object(recovery, "read_database") as read,
        ):
            with self.assertRaisesRegex(ValueError, "review"):
                recovery.dispatch(self.args("assess"), {}, None, None)
        read.assert_not_called()

    def v723_attempt(self, before, after):
        return {
            "kind": "attribution-attempt",
            "stage": "attempt",
            "tag": "v723-attempt01",
            "passed": False,
            "exitCode": 1,
            "fixtureAfterObservation": "captured",
            "fixtureAfterFailure": None,
            "testResult": {"outcomes": {race.TEST: "error"}},
            "acceptedAndFailedChain": self.prechange["chain"],
            "checkpoint": {"tag": "v723-checkpoint", "sha256": recovery.V723_CHECKPOINT_SHA},
            "fixtureBefore": before,
            "state": after["state"],
            "rowCommitments": after["rowCommitments"],
            "compatibleSnapshot": after["compatibleSnapshot"],
            "v2AuditCommitments": after["v2AuditCommitments"],
        }

    def continuation_mocks(self, failed=None, anchor_sha=None):
        stack = ExitStack()
        stack.enter_context(
            patch.object(
                recovery, "original_chain", return_value=(self.baseline, self.before, self.after)
            )
        )
        stack.enter_context(
            patch.object(
                recovery,
                "bound_prior_recovery",
                return_value=(self.continuation_bindings, {"observed": self.after}),
            )
        )
        stack.enter_context(
            patch.object(recovery, "digest", return_value=anchor_sha or recovery.V723_FAILED_SHA)
        )
        if failed is not None:
            stack.enter_context(patch.object(recovery, "decode_json", return_value=failed))
        return stack

    def test_continuation_binds_second_failed_attempt_and_linkage(self):
        before = deepcopy(self.after)
        after = deepcopy(self.after)
        after["v2AuditCommitments"] = {**after["v2AuditCommitments"], "extra-commitment": 1}
        failed = self.v723_attempt(before, after)
        with self.continuation_mocks(failed):
            baseline, before_v723, after_v723, bindings = recovery.continuation_chain(
                self.prechange
            )
        self.assertEqual(baseline, self.baseline)
        self.assertEqual(before_v723, before)
        self.assertEqual(after_v723, after)
        self.assertEqual(bindings, self.continuation_bindings)

    def test_continuation_rejects_tampered_anchor(self):
        with self.continuation_mocks(anchor_sha="0" * 64):
            with self.assertRaisesRegex(ValueError, "v723-failed-anchor"):
                recovery.continuation_chain(self.prechange)

    def test_continuation_rejects_failed_status_rewrite(self):
        failed = self.v723_attempt(deepcopy(self.after), deepcopy(self.after))
        failed["passed"] = True
        failed["exitCode"] = 0
        with self.continuation_mocks(failed):
            with self.assertRaisesRegex(ValueError, "v723-failed-stage"):
                recovery.continuation_chain(self.prechange)

    def test_continuation_rejects_obsolete_endpoint(self):
        before = deepcopy(self.after)
        before["state"] = {**before["state"], "revision": "s063_001"}
        failed = self.v723_attempt(before, deepcopy(self.after))
        with self.continuation_mocks(failed):
            with self.assertRaisesRegex(ValueError, "v723-before-differs"):
                recovery.continuation_chain(self.prechange)

    def test_continuation_preserves_both_failed_attempt_additions(self):
        before = deepcopy(self.after)
        after = deepcopy(self.after)
        # A dropped historical or v1alpha2 commitment must be rejected by check_retained.
        after["v2AuditCommitments"] = {
            key: value
            for key, value in after["v2AuditCommitments"].items()
            if key != next(iter(after["v2AuditCommitments"]))
        }
        failed = self.v723_attempt(before, after)
        with self.continuation_mocks(failed):
            with self.assertRaises(ValueError):
                recovery.continuation_chain(self.prechange)

    # VAL-R0724-01: the operational dispatch path exercises continuation validation, not
    # original_chain in isolation.

    def test_dispatch_assessment_rejects_obsolete_v722_endpoint(self):
        with (
            patch.object(recovery, "offline_review", return_value=self.review_data()),
            patch.object(recovery, "bound_review", return_value={}),
            self.mock_continuation(),
            patch.object(recovery, "read_database", return_value=self.after) as read,
        ):
            with self.assertRaisesRegex(ValueError, "state-drift"):
                recovery.dispatch(self.args("assess"), {}, None, None)
        read.assert_called_once_with(recovery.AFTER)

    def test_dispatch_assessment_rejects_dropped_second_attempt_commitment(self):
        dropped = deepcopy(self.v723_after)
        dropped["v2AuditCommitments"] = {
            key: value
            for key, value in dropped["v2AuditCommitments"].items()
            if key != "second-attempt-commitment"
        }
        with (
            patch.object(recovery, "offline_review", return_value=self.review_data()),
            patch.object(recovery, "bound_review", return_value={}),
            self.mock_continuation(),
            patch.object(recovery, "read_database", return_value=dropped),
        ):
            with self.assertRaisesRegex(ValueError, "state-drift"):
                recovery.dispatch(self.args("assess"), {}, None, None)

    def test_review_dispatch_is_fully_offline(self):
        with (
            patch.object(recovery, "offline_review", return_value=self.review_data()),
            self.mock_continuation(),
            patch.object(recovery, "read_database") as read,
        ):
            result = {}
            recovery.dispatch(self.args("review"), result, None, None)
        read.assert_not_called()
        self.assertEqual(result["continuation"], self.continuation_bindings)

    # VAL-R0724-03: the complete prior recovery chain and consumption marker are bound.

    def prior_report(self, kind, stage, tag):
        return {
            "kind": kind,
            "stage": stage,
            "tag": tag,
            "passed": True,
            "exitCode": 0,
            "review": {"tag": "v723-review", "sha256": recovery.V723_REVIEW_SHA},
        }

    def test_prior_recovery_rejects_mismatched_checkpoint_link(self):
        review = self.prior_report("offline-review", "review", "v723-review")
        assessment = self.prior_report("read-only-assessment", "assess", "v723-assess")
        checkpoint = self.prior_report("recovery-checkpoint", "approve", "v723-checkpoint")
        checkpoint["assessment"] = {"tag": "v723-assess", "sha256": "0" * 64}
        checkpoint["authorizedAttemptTag"] = "v723-attempt01"
        reports = {"review": review, "assess": assessment, "approve": checkpoint}
        with (
            patch.object(
                recovery,
                "_bound_prior_report",
                side_effect=lambda path, sha, kind, stage, tag: reports[stage],
            ),
            patch.object(recovery, "digest", return_value="0" * 64),
        ):
            with self.assertRaisesRegex(ValueError, "linkage"):
                recovery.bound_prior_recovery()

    def test_prior_recovery_rejects_missing_consumption_marker(self):
        review = self.prior_report("offline-review", "review", "v723-review")
        assessment = self.prior_report("read-only-assessment", "assess", "v723-assess")
        checkpoint = self.prior_report("recovery-checkpoint", "approve", "v723-checkpoint")
        checkpoint["assessment"] = {"tag": "v723-assess", "sha256": recovery.V723_ASSESS_SHA}
        checkpoint["authorizedAttemptTag"] = "v723-attempt01"
        reports = {"review": review, "assess": assessment, "approve": checkpoint}
        with TemporaryDirectory(dir=ROOT / "docs") as folder:
            with (
                patch.object(recovery, "ROOT", Path(folder)),
                patch.object(
                    recovery,
                    "_bound_prior_report",
                    side_effect=lambda path, sha, kind, stage, tag: reports[stage],
                ),
                patch.object(recovery, "digest", return_value="0" * 64),
            ):
                with self.assertRaisesRegex(ValueError, "marker-missing"):
                    recovery.bound_prior_recovery()

    def test_prior_recovery_rejects_changed_historical_recovery_evidence(self):
        with patch.object(
            recovery,
            "_bound_prior_report",
            side_effect=ValueError("unapproved-prior-recovery-anchor"),
        ):
            with self.assertRaisesRegex(ValueError, "anchor"):
                recovery.bound_prior_recovery()
