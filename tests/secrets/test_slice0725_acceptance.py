"""Slice 07.2.5 recovery acceptance bridge regression coverage (offline only)."""

import json
import unittest
from argparse import Namespace
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import run_slice072_handoff as handoff
import run_slice0723_recovery as recovery
import run_slice0725_acceptance as acceptance
from audit_lease_evidence import publish_json
from run_slice0723_offline import ROOT, verify_inputs


def valid_diagnostics():
    facts = dict(recovery.REQUIRED_RACE_FACTS)
    events = []
    for name in (
        "seed",
        "dispatch",
        "latch",
        "submission",
        "worker",
        "observer",
        "poll",
        "durable-latch",
        "blocked-assertion",
        "candidate-absence",
        "unrelated-scope",
    ):
        events.append({"boundary": name, "outcome": "entered"})
        events.append({"boundary": name, "outcome": "completed"})
    return {
        "facts": facts,
        "events": events,
        "testErrors": [],
        "testIdentifier": acceptance.ATTRIBUTION_TEST_IDS[0],
    }


def valid_attempt():
    return {
        "testResult": {
            "ids": list(acceptance.ATTRIBUTION_TEST_IDS),
            "outcomes": {name: "passed" for name in acceptance.ATTRIBUTION_TEST_IDS},
            "errors": 0,
            "failures": 0,
            "skips": 0,
        },
        "raceDiagnostics": valid_diagnostics(),
    }


class AcceptanceProofTests(unittest.TestCase):
    def test_valid_proof_is_accepted(self):
        attempt = valid_attempt()
        self.assertIs(acceptance.acceptance_proof(attempt), attempt)

    def test_missing_durable_latch_is_rejected(self):
        attempt = valid_attempt()
        attempt["raceDiagnostics"]["events"] = [
            e for e in attempt["raceDiagnostics"]["events"] if e["boundary"] != "durable-latch"
        ]
        with self.assertRaisesRegex(ValueError, "race-proof"):
            acceptance.acceptance_proof(attempt)

    def test_reversed_durable_latch_is_rejected(self):
        attempt = valid_attempt()
        attempt["raceDiagnostics"]["events"] = [
            {"boundary": "durable-latch", "outcome": "completed"},
            {"boundary": "durable-latch", "outcome": "entered"},
        ]
        with self.assertRaisesRegex(ValueError, "race-proof"):
            acceptance.acceptance_proof(attempt)

    def test_failed_durable_latch_is_rejected(self):
        attempt = valid_attempt()
        attempt["raceDiagnostics"]["events"] = [
            {"boundary": "durable-latch", "outcome": "entered"},
            {"boundary": "durable-latch", "outcome": "error"},
        ]
        with self.assertRaisesRegex(ValueError, "race-proof"):
            acceptance.acceptance_proof(attempt)

    def test_missing_candidate_absence_boundary_is_rejected(self):
        attempt = valid_attempt()
        attempt["raceDiagnostics"]["events"] = [
            e for e in attempt["raceDiagnostics"]["events"] if e["boundary"] != "candidate-absence"
        ]
        with self.assertRaisesRegex(ValueError, "boundary"):
            acceptance.acceptance_proof(attempt)

    def test_wrong_test_population_is_rejected(self):
        attempt = valid_attempt()
        attempt["testResult"]["ids"] = attempt["testResult"]["ids"][:-1]
        with self.assertRaisesRegex(ValueError, "population-drift"):
            acceptance.acceptance_proof(attempt)

    def test_any_failed_test_is_rejected(self):
        attempt = valid_attempt()
        attempt["testResult"]["outcomes"][acceptance.ATTRIBUTION_TEST_IDS[0]] = "failed"
        with self.assertRaisesRegex(ValueError, "not-passed"):
            acceptance.acceptance_proof(attempt)

    def test_any_error_or_skip_is_rejected(self):
        for field in ("errors", "failures", "skips"):
            with self.subTest(field=field):
                attempt = valid_attempt()
                attempt["testResult"][field] = 1
                with self.assertRaisesRegex(ValueError, "outcome-mismatch"):
                    acceptance.acceptance_proof(attempt)


class AcceptanceAuthorizationTests(unittest.TestCase):
    def acceptance_args(self, stage, **overrides):
        review, read, owner, fixtures = acceptance.CONSENT[stage]
        args = {
            "stage": stage,
            "tag": "accept1" if stage == "accept" else "review1",
            "reviewed_source_sha": "a" * 64,
            "previous": None if stage == "review" else "review1",
            "previous_sha": None if stage == "review" else "b" * 64,
            "authorize_review": review,
            "authorize_read_only": read,
            "authorize_architecture_owner": owner,
            "authorize_fixtures": fixtures,
            "offline_tag": "candidate01",
            "quality_tag": "candidate01",
            "foundation_tag": "candidate01",
        }
        return Namespace(**(args | overrides))

    def test_accept_requires_owner_and_read_only(self):
        acceptance.authorize(self.acceptance_args("accept"))
        for flag, value in (
            ("authorize_architecture_owner", False),
            ("authorize_read_only", False),
            ("authorize_fixtures", True),
            ("authorize_review", True),
        ):
            with self.subTest(flag=flag), self.assertRaisesRegex(ValueError, "authorization"):
                acceptance.authorize(self.acceptance_args("accept", **{flag: value}))

    def test_accept_requires_review_predecessor(self):
        with self.assertRaisesRegex(ValueError, "predecessor"):
            acceptance.authorize(self.acceptance_args("accept", previous=None, previous_sha=None))

    def test_review_requires_review_consent_only(self):
        acceptance.authorize(self.acceptance_args("review"))
        with self.assertRaisesRegex(ValueError, "authorization"):
            acceptance.authorize(self.acceptance_args("review", authorize_read_only=True))


class SuccessfulChainBindingTests(unittest.TestCase):
    def test_binds_real_successful_chain(self):
        prechange, _ = verify_inputs()
        baseline, after_v723, after_success, v723_bindings, v724_bindings, attempt = (
            acceptance.bind_successful_chain(prechange)
        )
        self.assertEqual(after_success["state"]["revision"], "s072_001")
        self.assertEqual(v724_bindings["successfulAttempt"]["sha256"], acceptance.V724_ATTEMPT_SHA)
        self.assertEqual(attempt["approvedSourceSha256"], acceptance.CANDIDATE11_SOURCE_DIGEST)
        acceptance.acceptance_proof(attempt)

    def test_rejects_tampered_successful_attempt_anchor(self):
        prechange, _ = verify_inputs()
        with patch.object(acceptance, "digest", return_value="0" * 64):
            with self.assertRaisesRegex(ValueError, "successful-attempt-anchor"):
                acceptance.bind_successful_chain(prechange)

    def test_rejects_missing_v724_consumption_marker(self):
        prechange, _ = verify_inputs()
        with TemporaryDirectory(dir=ROOT / "docs") as folder:
            local = Path(folder)
            with patch.object(acceptance, "ROOT", local):
                with self.assertRaisesRegex(ValueError, "consumption-marker-missing"):
                    acceptance.bind_successful_chain(prechange)


class RecoveryAcceptanceValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.sources = verify_inputs()
        cls.attempt = json.loads((ROOT / acceptance.V724_ATTEMPT).read_bytes())
        cls.retained = recovery.capture_fields(cls.attempt)

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.local = Path(folder.name)
        docs = ROOT / "docs"
        historical = {
            *docs.glob("slice-07-2-2-live-*.json"),
            *docs.glob("slice-07-2-2-*-candidate02*.json"),
            *docs.glob("slice-07-2-3-recovery-*.json"),
            *docs.glob("slice-07-2-3-*-candidate07*.json"),
            *docs.glob("slice-07-2-3-*-candidate11*.json"),
            *docs.glob(".slice0723-used-*/attempt.json"),
        }
        for source in historical:
            target = self.local / source.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
        for module in (handoff, recovery, acceptance):
            patcher = patch.object(module, "ROOT", self.local)
            patcher.start()
            self.addCleanup(patcher.stop)
        for stage in ("offline", "quality", "foundation"):
            source = docs / f"slice-07-2-5-{stage}-candidate01.json"
            record = json.loads(source.read_bytes())
            record.update(sources=self.sources, tag="bridge-test")
            target = self.local / "docs" / f"slice-07-2-5-{stage}-bridge-test.json"
            publish_json(target, record)
            if "companionSha256" in record:
                original = source.with_name(source.stem + "-companion.json")
                companion = target.with_name(target.stem + "-companion.json")
                companion.write_bytes(original.read_bytes())
        review_path = acceptance.evidence_path("review", "review-test")
        review = self.approval_record("review")
        publish_json(review_path, review)
        with patch.object(acceptance, "read_database", return_value=self.retained):
            self.record = self.approval_record(
                "accept", previous="review-test", previous_sha=handoff.digest(review_path)
            )

    def approval_record(self, stage, *, previous=None, previous_sha=None):
        review, read, owner, fixtures = acceptance.CONSENT[stage]
        tag = "review-test" if review else "accept1"
        args = Namespace(
            stage=stage,
            tag=tag,
            reviewed_source_sha=acceptance.canonical_sha(self.sources),
            previous=previous,
            previous_sha=previous_sha,
            authorize_review=review,
            authorize_read_only=read,
            authorize_architecture_owner=owner,
            authorize_fixtures=fixtures,
            offline_tag="bridge-test",
            quality_tag="bridge-test",
            foundation_tag="bridge-test",
        )
        result = dict.fromkeys(
            (
                "postgresqlAccessed",
                "fixtureExecutionAuthorized",
                "migrationExecuted",
                "productionExecuted",
                "attributionAccepted",
                "stage08Authorized",
            ),
            False,
        )
        result.update(kind=acceptance.KINDS[stage], stage=stage, tag=tag, passed=True, exitCode=0)
        acceptance.dispatch(args, result, None, None)
        return result

    def publish(self, **overrides):
        path = acceptance.evidence_path("accept", "accept1")
        publish_json(path, self.record | overrides)
        return path

    def consume(self):
        return handoff.recovery_acceptance("accept1", self.sources)

    def test_valid_acceptance_is_accepted(self):
        path = self.publish()
        self.assertEqual(self.consume(), (path, self.record))
        self.assertNotEqual(self.record["sources"], self.record["bridgeSources"])

    def test_raw_recovery_attempt_is_rejected(self):
        self.publish(kind="attribution-attempt", stage="attempt")
        with self.assertRaisesRegex(ValueError, "unreviewed-recovery-acceptance"):
            self.consume()

    def test_missing_historical_evidence_is_rejected(self):
        self.publish()
        (self.local / acceptance.V724_ATTEMPT).unlink()
        with self.assertRaises(FileNotFoundError):
            self.consume()

    def test_missing_original_sources_is_rejected(self):
        del self.record["originalSources"]
        self.publish()
        with self.assertRaisesRegex(ValueError, "context-drift"):
            self.consume()

    def test_attribution_not_accepted_is_rejected(self):
        self.publish(attributionAccepted=False)
        with self.assertRaisesRegex(ValueError, "unreviewed-recovery-acceptance"):
            self.consume()

    def test_self_consistent_empty_source_bindings_are_rejected(self):
        self.publish(bridgeSources={}, bridgeSourceSha256=acceptance.canonical_sha({}))
        with self.assertRaisesRegex(ValueError, "bridge-source-drift"):
            handoff.recovery_acceptance("accept1", {})

    def test_actual_bridge_source_drift_is_rejected(self):
        new_sources = self.sources | {"scripts/changed.py": "a" * 64}
        self.publish(
            bridgeSources=new_sources, bridgeSourceSha256=acceptance.canonical_sha(new_sources)
        )
        with self.assertRaisesRegex(ValueError, "current-source-drift"):
            handoff.recovery_acceptance("accept1", new_sources)

    def test_missing_owner_review_is_rejected(self):
        self.publish()
        acceptance.evidence_path("review", "review-test").unlink()
        with self.assertRaises(FileNotFoundError):
            self.consume()

    def test_tampered_capture_with_new_digest_is_rejected(self):
        observed = deepcopy(self.retained)
        observed["v2AuditCommitments"].clear()
        self.publish(**observed, observedSha256=acceptance.canonical_sha(observed))
        with self.assertRaisesRegex(ValueError, "state-drift"):
            self.consume()

    def test_empty_test_populations_are_rejected(self):
        self.publish(offlineIds=[], postgresqlIds=[])
        with self.assertRaisesRegex(ValueError, "context-drift"):
            self.consume()

    def test_mismatched_requested_tag_or_read_only_flags_are_rejected(self):
        for overrides in ({"tag": "other"}, {"readOnlyAuthorized": False}):
            with self.subTest(overrides=overrides):
                path = self.publish(**overrides)
                try:
                    with self.assertRaisesRegex(ValueError, "unreviewed-recovery-acceptance"):
                        self.consume()
                finally:
                    path.unlink()

    def test_tampered_capture_digests_are_rejected(self):
        for key in ("observedSha256", "retainedAfterSha256"):
            with self.subTest(key=key):
                path = self.publish(**{key: "0" * 64})
                try:
                    with self.assertRaisesRegex(ValueError, "digest-drift|context-drift"):
                        self.consume()
                finally:
                    path.unlink()

    def test_missing_bridge_companion_is_rejected(self):
        self.publish()
        (self.local / "docs/slice-07-2-5-offline-bridge-test-companion.json").unlink()
        with self.assertRaises(FileNotFoundError):
            self.consume()

    def test_occurrence_of_each_consumption_marker_is_required(self):
        for sha in (recovery.V723_ASSESS_SHA, acceptance.V724_ASSESS_SHA):
            marker = self.local / f"docs/.slice0723-used-{sha}/attempt.json"
            data = marker.read_bytes()
            if not acceptance.evidence_path("accept", "accept1").exists():
                self.publish()
            marker.unlink()
            with self.assertRaisesRegex(ValueError, "consumption-marker-missing"):
                self.consume()
            marker.write_bytes(data)

    def test_actual_continuation_dispatch_to_closeout_rebinds_full_chain(self):
        anchor = self.publish()
        current = deepcopy(self.retained)
        stages = handoff.STAGES[7:]
        tags = {stage: f"stage{index}" for index, stage in enumerate(stages, start=8)}
        outputs = {}

        def read_database(revision):
            self.assertEqual(revision, handoff.AFTER)
            return deepcopy(current)

        def run_fixtures(stage, reviewed, scratch, companion, evidence):
            self.assertEqual(reviewed["postgresqlIds"], self.record["postgresqlIds"])
            evidence.update(testRunStarted=True, testResult={"passed": True})
            if stage == "secret":
                current["v2AuditCommitments"]["a" * 64] = 1
                current["state"]["sequence"][0] += 1

        def ledger(expected):
            self.assertEqual(expected, current)
            return deepcopy(current)

        def stage_args(stage, previous):
            return Namespace(
                stage=stage,
                tag=tags[stage],
                previous=previous,
                recovery_acceptance="accept1" if stage == "secret" else None,
                authorize_review=stage in handoff.REVIEW,
                authorize_read_only=stage in handoff.READ | handoff.FIXTURES,
                authorize_migration=stage in handoff.MIGRATION,
                authorize_fixtures=stage in handoff.FIXTURES,
                authorize_legacy_fixture_rebuild=stage in handoff.LEGACY,
                offline_tag=None,
                quality_tag=None,
                foundation_tag=None,
            )

        with (
            patch.object(handoff, "read_database", side_effect=read_database) as reader,
            patch.object(handoff, "execute_tests", side_effect=run_fixtures) as runner,
            patch.object(handoff, "ledger", side_effect=ledger) as ledger_run,
        ):
            previous = None
            for stage in stages:
                args = stage_args(stage, previous)
                handoff.authorize(args)
                result = {
                    "stage": stage,
                    "tag": args.tag,
                    "sources": self.sources,
                    "exitCode": 0,
                    "passed": True,
                    "postgresqlAccessed": False,
                }
                handoff.dispatch(args, self.sources, result, None, None)
                previous = args.tag
                path = self.local / f"docs/slice-07-2-2-live-{previous}.json"
                publish_json(path, result)
                outputs[stage] = (path, result)
            self.assertEqual(runner.call_count, 4)
            ledger_run.assert_called_once()
            closeout = outputs["closeout"][1]
            self.assertIn("Owner review required", closeout["disposition"])
            self.assertIs(closeout["postgresqlAccessed"], False)
            self.assertEqual(closeout["originalSources"], self.record["originalSources"])
            preserved = outputs["preservation"][1]
            self.assertTrue(
                all(entry["preserved"] for entry in preserved["historicalSubset"].values())
            )
            self.assertEqual(preserved["v2AuditCommitments"], current["v2AuditCommitments"])
            capture_path = outputs["capture"][0]
            contents = capture_path.read_bytes()
            capture_path.write_bytes(contents + b"\n")
            closeout_args = stage_args("closeout", tags["preservation"])
            reads = reader.call_count
            with self.assertRaisesRegex(ValueError, "predecessor-fingerprint-mismatch"):
                handoff.dispatch(closeout_args, self.sources, {}, None, None)
            capture_path.write_bytes(contents)
            anchor.unlink()
            with self.assertRaises(FileNotFoundError):
                handoff.dispatch(closeout_args, self.sources, {}, None, None)
            self.assertEqual(reader.call_count, reads)


def full_capture():
    return {
        "state": {},
        "rowCommitments": {},
        "compatibleSnapshot": {},
        "v2AuditCommitments": {},
        "preflightTag": "v722-pre",
        "verifiedTag": "v722-verify",
    }


class SecretStageContinuationTests(unittest.TestCase):
    def setUp(self):
        self.prechange, self.sources = verify_inputs()

    def secret_args(self, recovery_acceptance=None, previous="previous", **overrides):
        args = {
            "stage": "secret",
            "tag": "secret1",
            "previous": previous,
            "recovery_acceptance": recovery_acceptance,
            "authorize_review": False,
            "authorize_read_only": True,
            "authorize_migration": False,
            "authorize_fixtures": True,
            "authorize_legacy_fixture_rebuild": False,
            "offline_tag": None,
            "quality_tag": None,
            "foundation_tag": None,
        }
        return Namespace(**(args | overrides))

    def test_secret_requires_recovery_acceptance_or_normal_predecessor(self):
        handoff.authorize(self.secret_args(recovery_acceptance="accept1", previous=None))
        handoff.authorize(self.secret_args())
        with self.assertRaisesRegex(ValueError, "predecessor"):
            handoff.authorize(self.secret_args(previous=None))
        with self.assertRaisesRegex(ValueError, "recovery-acceptance-only-for-secret"):
            handoff.authorize(self.secret_args(recovery_acceptance="accept1", previous="x"))

    def test_secret_recovery_path_uses_acceptance_record(self):
        acceptance_record = {
            "state": {},
            "rowCommitments": {},
            "compatibleSnapshot": {},
            "v2AuditCommitments": {},
            "preflightTag": "v722-pre",
            "verifiedTag": "v722-verify",
            "offlineIds": [],
            "postgresqlIds": [],
            "offlineEvidence": {},
            "originalSources": {"scripts/x.py": "a" * 64},
        }
        with (
            patch.object(
                handoff, "recovery_acceptance", return_value=(ROOT / "x", acceptance_record)
            ) as ra,
            patch.object(handoff, "predecessor", return_value=(ROOT / "y", full_capture())),
            patch.object(handoff, "digest", return_value="c" * 64),
            patch.object(handoff, "fixture_stage"),
            patch.object(handoff, "read_database"),
        ):
            result = {}
            handoff.dispatch(
                self.secret_args(recovery_acceptance="accept1", previous=None),
                {},
                result,
                None,
                None,
            )
            ra.assert_called_once()
            self.assertEqual(result["predecessor"]["recoveryAcceptance"], True)
            self.assertEqual(result["originalSources"], {"scripts/x.py": "a" * 64})

    def test_secret_normal_path_uses_attribution_predecessor(self):
        with (
            patch.object(handoff, "recovery_acceptance") as ra,
            patch.object(handoff, "predecessor", return_value=(ROOT / "y", full_capture())) as pd,
            patch.object(handoff, "digest", return_value="c" * 64),
            patch.object(handoff, "fixture_stage"),
            patch.object(handoff, "read_database"),
        ):
            result = {}
            handoff.dispatch(self.secret_args(), {}, result, None, None)
            ra.assert_not_called()
            pd.assert_called()
            self.assertNotIn("recoveryAcceptance", result["predecessor"])

    def test_original_normal_predecessor_path_remains_supported(self):
        handoff.predecessor("v722-noop", "ledger-noop", self.prechange["originalSources"])
        with self.assertRaisesRegex(ValueError, "unreviewed-predecessor"):
            handoff.predecessor("v722-attr", "attribution", self.prechange["originalSources"])


class AcceptanceDispatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prechange, cls.sources = verify_inputs()
        (
            cls.baseline,
            cls.after_v723,
            cls.after_success,
            cls.v723_bindings,
            cls.v724_bindings,
            cls.attempt,
        ) = acceptance.bind_successful_chain(cls.prechange)

    def args(self, stage, **overrides):
        review, read, owner, fixtures = acceptance.CONSENT[stage]
        args = {
            "stage": stage,
            "tag": "accept1" if stage == "accept" else "review1",
            "reviewed_source_sha": acceptance.canonical_sha(self.sources),
            "previous": None if stage == "review" else "review1",
            "previous_sha": None if stage == "review" else "b" * 64,
            "authorize_review": review,
            "authorize_read_only": read,
            "authorize_architecture_owner": owner,
            "authorize_fixtures": fixtures,
            "offline_tag": "candidate01",
            "quality_tag": "candidate01",
            "foundation_tag": "candidate01",
        }
        return Namespace(**(args | overrides))

    def review_data(self):
        return {
            **acceptance.approved_population(),
            "offlineEvidence": {"offline": {"sha256": "a" * 64}},
        }

    def test_valid_owner_acceptance_sets_attribution_accepted(self):
        with (
            patch.object(acceptance, "verify_inputs", return_value=(self.prechange, self.sources)),
            patch.object(
                acceptance,
                "bind_successful_chain",
                return_value=(
                    self.baseline,
                    self.after_v723,
                    self.after_success,
                    {},
                    {},
                    self.attempt,
                ),
            ),
            patch.object(acceptance, "offline_review", return_value=self.review_data()),
            patch.object(acceptance, "bound_review", return_value={}),
            patch.object(acceptance, "read_database", return_value=self.after_success),
            patch.object(acceptance, "acceptance_proof", return_value=self.attempt),
        ):
            result = {}
            acceptance.dispatch(self.args("accept"), result, None, None)
        self.assertIs(result["attributionAccepted"], True)
        # The capture is flattened so the acceptance record carries the Stage 08 capture keys.
        for key in ("state", "rowCommitments", "compatibleSnapshot", "v2AuditCommitments"):
            self.assertIn(key, result)

    def test_acceptance_record_satisfies_recovery_acceptance(self):
        with (
            patch.object(acceptance, "verify_inputs", return_value=(self.prechange, self.sources)),
            patch.object(
                acceptance,
                "bind_successful_chain",
                return_value=(
                    self.baseline,
                    self.after_v723,
                    self.after_success,
                    self.v723_bindings,
                    self.v724_bindings,
                    self.attempt,
                ),
            ),
            patch.object(acceptance, "offline_review", return_value=self.review_data()),
            patch.object(acceptance, "bound_review", return_value={}),
            patch.object(acceptance, "read_database", return_value=self.after_success),
            patch.object(acceptance, "acceptance_proof", return_value=self.attempt),
        ):
            result = {
                "kind": "attribution-acceptance",
                "stage": "accept",
                "tag": "accept1",
                "passed": True,
                "exitCode": 0,
                "migrationExecuted": False,
                "productionExecuted": False,
                "fixtureExecutionAuthorized": False,
                "stage08Authorized": False,
            }
            acceptance.dispatch(self.args("accept"), result, None, None)
        self.assertIs(result["attributionAccepted"], True)
        self.assertEqual(
            result["successfulRecovery"]["successfulAttempt"],
            {"tag": "v724-attempt01", "sha256": acceptance.V724_ATTEMPT_SHA},
        )

    def test_acceptance_rejects_retained_endpoint_drift(self):
        drifted = deepcopy(self.after_success)
        drifted["state"] = {**drifted["state"], "revision": "s063_001"}
        with (
            patch.object(acceptance, "verify_inputs", return_value=(self.prechange, self.sources)),
            patch.object(
                acceptance,
                "bind_successful_chain",
                return_value=(
                    self.baseline,
                    self.after_v723,
                    self.after_success,
                    {},
                    {},
                    self.attempt,
                ),
            ),
            patch.object(acceptance, "offline_review", return_value=self.review_data()),
            patch.object(acceptance, "bound_review", return_value={}),
            patch.object(acceptance, "read_database", return_value=drifted),
        ):
            with self.assertRaisesRegex(ValueError, "state-drift"):
                acceptance.dispatch(self.args("accept"), {}, None, None)

    def test_acceptance_rejects_sequence_rewind(self):
        rewound = deepcopy(self.after_success)
        rewound["state"] = {**rewound["state"], "sequence": [0, False]}
        with (
            patch.object(acceptance, "verify_inputs", return_value=(self.prechange, self.sources)),
            patch.object(
                acceptance,
                "bind_successful_chain",
                return_value=(
                    self.baseline,
                    self.after_v723,
                    self.after_success,
                    {},
                    {},
                    self.attempt,
                ),
            ),
            patch.object(acceptance, "offline_review", return_value=self.review_data()),
            patch.object(acceptance, "bound_review", return_value={}),
            patch.object(acceptance, "read_database", return_value=rewound),
        ):
            with self.assertRaises(ValueError):
                acceptance.dispatch(self.args("accept"), {}, None, None)

    def test_review_dispatch_is_fully_offline(self):
        with (
            patch.object(acceptance, "verify_inputs", return_value=(self.prechange, self.sources)),
            patch.object(
                acceptance,
                "bind_successful_chain",
                return_value=(
                    self.baseline,
                    self.after_v723,
                    self.after_success,
                    {},
                    {},
                    self.attempt,
                ),
            ),
            patch.object(acceptance, "offline_review", return_value=self.review_data()),
            patch.object(acceptance, "read_database") as read,
        ):
            result = {}
            acceptance.dispatch(self.args("review"), result, None, None)
        read.assert_not_called()
        self.assertEqual(result["approvedSourceSha256"], acceptance.CANDIDATE11_SOURCE_DIGEST)


if __name__ == "__main__":
    unittest.main()
