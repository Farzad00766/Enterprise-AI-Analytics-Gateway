import json
import os
import unittest
from argparse import Namespace
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, Mock, patch

import run_slice072_handoff as handoff
import run_slice0723_recovery as earlier
import run_slice0725_acceptance as bridge
import run_slice0726_recovery as recovery
import slice0726_execution as execution
import slice0726_fixture as fixture
import slice0726_target as policy_target
from audit_lease_evidence import publish_json
from run_slice0721_offline import run_population
from run_slice0726_target import container_identity
from slice0726_target import DATABASE, PORT, ROLES, PolicyTarget, load_target
from sqlalchemy.engine import URL


class FixtureBoundaryTests(unittest.TestCase):
    def test_isolated_server_identity_is_checked_before_fixture_use(self):
        urls = {
            key: f"postgresql+psycopg://{role}:fixture@127.0.0.1:{PORT}/{DATABASE}"
            for key, role in ROLES.items()
        }
        target = PolicyTarget("a" * 32, urls)
        listeners = []

        def listen(*_):
            def register(callback):
                listeners.append(callback)
                return callback

            return register

        engine = Mock()
        driver = MagicMock()
        cursor = driver.cursor.return_value.__enter__.return_value
        with (
            patch.object(policy_target.TestDatabase, "engine", return_value=engine),
            patch.object(policy_target.event, "listens_for", side_effect=listen),
            patch.object(policy_target, "verify_target"),
        ):
            target.engine("context")
        for observed in ((170007, False), (170006, True)):
            cursor.fetchone.return_value = observed
            with self.subTest(observed=observed), self.assertRaisesRegex(ValueError, "identity"):
                listeners[0](driver, None)

    def test_population_rejects_duplicate_expected_ids_and_nonpassing_results(self):
        for expected, outcomes in ((["case", "case"], {"case": "passed"}), (["case"], {})):
            result = {
                "ids": expected,
                "testsRun": len(expected),
                "passedCount": len(expected),
                "outcomes": outcomes,
                "passed": True,
                "errors": 0,
                "failures": 0,
                "skips": 0,
            }
            with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, "component"):
                execution.check_population(result, expected)

    def test_canonical_empty_and_preservation_are_independent_requirements(self):
        prechange, _ = recovery.verify_inputs()
        _, _, retained = recovery.historical(prechange)
        execution.legacy_empty(retained)
        changed = deepcopy(retained)
        changed["compatibleSnapshot"][min(handoff.LEGACY_EMPTY_TABLES)]["count"] = 1
        with self.assertRaisesRegex(ValueError, "legacy-empty"):
            execution.legacy_empty(changed)
        changed = deepcopy(retained)
        changed["rowCommitments"]["audit.events"].pop(
            next(iter(changed["rowCommitments"]["audit.events"]))
        )
        with self.assertRaisesRegex(ValueError, "record-digest"):
            handoff.preservation(retained, changed, legacy_rebuild=False)

    def test_postgresql_stage_empty_offline_partition_runs_no_tests(self):
        state = {"components": {}}
        with patch.object(handoff, "run_population") as run:
            execution.run_group(state, {"offline": []}, {}, "offline")
        run.assert_not_called()
        self.assertEqual(state["components"]["offline"]["testsRun"], 0)

    def test_isolated_config_cannot_resolve_to_canonical_endpoint(self):
        urls = {
            key: f"postgresql+psycopg://{role}:fixture@127.0.0.1:{PORT}/{DATABASE}"
            for key, role in ROLES.items()
        }
        self.assertEqual(PolicyTarget("a" * 32, urls).identity["port"], PORT)
        urls["context"] = urls["context"].replace(str(PORT), "55432")
        with self.assertRaisesRegex(ValueError, "address-or-role"):
            PolicyTarget("a" * 32, urls)
        with self.assertRaisesRegex(ValueError, "canonical-configuration"):
            load_target(Path(".slice02-test") / "not-accessed")

    def test_container_requires_its_own_volume_and_port(self):
        container = {
            "Config": {
                "Image": "postgres:17.7-bookworm",
                "Labels": {
                    "com.docker.compose.project": "eaag-s0726-policy",
                    "eaag.test-only": "s0726-policy-isolated",
                },
            },
            "Mounts": [
                {
                    "Type": "volume",
                    "Name": "eaag-s0726-policy-data",
                    "Destination": "/var/lib/postgresql/data",
                }
            ],
            "NetworkSettings": {
                "Ports": {"5432/tcp": [{"HostIp": "127.0.0.1", "HostPort": str(PORT)}]}
            },
        }
        container_identity(container)
        container["Mounts"][0]["Name"] = "canonical"
        with self.assertRaisesRegex(ValueError, "unapproved-policy-container"):
            container_identity(container)

    def test_destructive_consent_run_scope_and_target_precede_connection(self):
        engine = Mock(
            url=URL.create(
                "postgresql+psycopg",
                username="eaag_s02_migrator",
                host="127.0.0.1",
                port=55432,
                database=DATABASE,
            )
        )
        with patch.object(fixture, "verify_target") as check:
            with self.assertRaisesRegex(ValueError, "consent-or-run"):
                fixture.require_legacy_fixture(engine, "test_case")
            with (
                fixture.legacy_execution("postgresql", "10"),
                patch.dict(
                    os.environ,
                    {"EAAG_SLICE02_RUN_ID": "9"},
                ),
            ):
                with self.assertRaisesRegex(ValueError, "consent-or-run"):
                    fixture.require_legacy_fixture(engine, "test_case")
            check.assert_not_called()
            with (
                fixture.legacy_execution("combined", "10"),
                patch.dict(
                    os.environ,
                    {"EAAG_SLICE02_RUN_ID": "10"},
                ),
            ):
                with self.assertRaisesRegex(ValueError, "consent-or-run"):
                    fixture.require_legacy_fixture(engine, "runTest")
                self.assertEqual(fixture.require_legacy_fixture(engine, "test_case"), "10")
            check.assert_called_once_with(engine, "eaag_s02_migrator")
            engine.url = engine.url.set(port=PORT)
            with (
                fixture.legacy_execution("postgresql", "10"),
                patch.dict(os.environ, {"EAAG_SLICE02_RUN_ID": "10"}),
                self.assertRaisesRegex(ValueError, "unexpected-legacy-fixture-target"),
            ):
                fixture.require_legacy_fixture(engine, "test_case")

    def test_partition_has_exact_disjoint_target_populations(self):
        pg = sorted(execution.POLICY_IDS | {"canonical"})
        groups = execution.partition([*pg, "offline"], pg)
        self.assertEqual(groups["offline"], ["offline"])
        self.assertEqual(groups["canonical"], ["canonical"])
        self.assertEqual(set(groups["policy"]), execution.POLICY_IDS)
        with self.assertRaisesRegex(ValueError, "unapproved-stage-test-partition"):
            execution.partition([*pg, "canonical"], pg)
        with self.assertRaisesRegex(ValueError, "unapproved-stage-test-partition"):
            execution.partition(["canonical", min(execution.POLICY_IDS), "offline"], pg)

    def test_sanitized_diagnostics_preserve_primary_before_cleanup(self):
        class Case(unittest.TestCase):
            def cleanup(self):
                raise RuntimeError("PRIVATE_CLEANUP")

            def runTest(self):
                self.addCleanup(self.cleanup)
                self.fail("PRIVATE_PRIMARY")

        case = Case()
        report = run_population([case], bounded_diagnostics=True)
        self.assertEqual(report["outcomes"][case.id()], "failed")
        errors = [d for d in report["safeDiagnostics"] if "phase" in d]
        self.assertEqual([d["phase"] for d in errors], ["test", "cleanup"])
        self.assertNotIn("PRIVATE", json.dumps(report))


class RecoveryChainTests(unittest.TestCase):
    def test_owner_recovery_and_actual_predecessors_through_closeout(self):
        prechange, sources = recovery.verify_inputs()
        failed, _, retained = recovery.historical(prechange)
        approved = recovery.approved_population()
        with TemporaryDirectory() as folder:
            local = Path(folder)
            orig = recovery.ROOT
            docs = orig / "docs"
            for pattern in (
                "slice-07-2-2-live-*.json",
                "slice-07-2-2-*-candidate02*.json",
                "slice-07-2-3-recovery-*.json",
                "slice-07-2-3-*-candidate07*.json",
                "slice-07-2-3-*-candidate11*.json",
                ".slice0723-used-*/attempt.json",
                "slice-07-2-5-*.json",
            ):
                for src in docs.glob(pattern):
                    dest = local / src.relative_to(orig)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(src.read_bytes())
            for stage in ("offline", "quality", "foundation"):
                path = local / "docs" / f"slice-07-2-5-{stage}-candidate02.json"
                report = json.loads(path.read_bytes())
                report.update(sources=sources, tag="unit")
                new = local / "docs" / f"slice-07-2-6-{stage}-unit.json"
                publish_json(new, report)
                if "companionSha256" in report:
                    old = path.with_name(path.stem + "-companion.json")
                    new.with_name(new.stem + "-companion.json").write_bytes(old.read_bytes())

            target = Mock(identity={"targetId": "policy", "port": PORT})
            stopped = deepcopy(retained)
            target_capture = deepcopy(retained)
            groups = execution.partition(failed["testResult"]["ids"], approved["postgresqlIds"])

            def result_for(ids):
                return {
                    "ids": ids,
                    "testsRun": len(ids),
                    "passedCount": len(ids),
                    "outcomes": dict.fromkeys(ids, "passed"),
                    "failures": 0,
                    "errors": 0,
                    "skips": 0,
                    "passed": True,
                }

            def external_executor(stage, reviewed, scratch, companion, evidence, **kwargs):
                selected = groups
                if stage in handoff.LEGACY:
                    pg = reviewed["postgresqlIds"]
                    ids = pg + (reviewed["offlineIds"] if stage == "combined" else [])
                    selected = execution.partition(ids, pg)
                components = {key: result_for(ids) for key, ids in selected.items()}
                for key, tag in evidence.get("componentTags", {}).items():
                    components[key]["componentTag"] = tag
                components["policy"]["targetIdentity"] = target.identity
                evidence.update(
                    testRunStarted=True,
                    testResult={"passed": True},
                    isolatedIdentity=target.identity,
                    isolatedBefore=target_capture,
                    isolatedAfter=target_capture,
                    isolatedAfterObservation="captured",
                    components=components,
                )

            def args(stage, predecessor):
                return Namespace(
                    stage=stage,
                    tag=f"unit-{stage}",
                    previous=predecessor["tag"] if predecessor else None,
                    previous_sha=predecessor["sha256"] if predecessor else None,
                    reviewed_source_sha=recovery.canonical_sha(sources),
                    policy_config="mock" if stage in {"assess", "attempt"} else None,
                    attempt_tag="unit-attempt" if stage == "approve" else None,
                    offline_tag="unit",
                    quality_tag="unit",
                    foundation_tag="unit",
                    **{
                        f"authorize_{f.replace('-', '_')}": f in recovery.CONSENT[stage]
                        for f in ("architecture-owner", "fixtures", "read-only", "review")
                    },
                )

            def stage_result(stage, previous):
                namespace = args(stage, previous)
                data = {
                    "kind": recovery.KINDS[stage],
                    "stage": stage,
                    "tag": namespace.tag,
                    "consent": list(recovery.CONSENT[stage]),
                    "stage10Authorized": False,
                    "passed": True,
                    "exitCode": 0,
                }
                recovery.dispatch(namespace, data, local, local / "unused.json")
                publish_json(recovery.path_for(stage, namespace.tag), data)
                return recovery.link(data)

            with (
                patch.object(handoff, "ROOT", local),
                patch.object(bridge, "ROOT", local),
                patch.object(earlier, "ROOT", local),
                patch.object(recovery, "ROOT", local),
                patch.object(handoff, "read_database", side_effect=lambda _: deepcopy(stopped)),
                patch.object(handoff, "ledger", side_effect=lambda expected: deepcopy(expected)),
                patch.object(recovery, "read_policy", return_value=target_capture),
                patch.object(recovery, "load_target", return_value=target),
                patch.object(recovery, "execute", side_effect=external_executor),
                patch("slice0726_target.load_target", return_value=target),
                patch.object(execution, "execute", side_effect=external_executor),
            ):
                review = stage_result("review", None)
                assessment = stage_result("assess", review)
                checkpoint = stage_result("approve", assessment)
                # The checkpoint's target identity cannot be substituted before execution.
                with (
                    patch.object(
                        recovery, "load_target", return_value=Mock(identity={"targetId": "foreign"})
                    ),
                    self.assertRaisesRegex(ValueError, "target-mismatch"),
                ):
                    recovery.dispatch(args("attempt", checkpoint), {}, local, local / "unused")
                attempt = stage_result("attempt", checkpoint)
                with self.assertRaises(FileExistsError):
                    recovery.dispatch(args("attempt", checkpoint), {}, local, local / "unused")
                attempt_path = recovery.path_for("attempt", attempt["tag"])
                raw = attempt_path.read_bytes()
                for mutation in ("duplicate", "missing", "errored", "after-drift"):
                    with self.subTest(mutation=mutation):
                        bad = json.loads(raw)
                        if mutation == "duplicate":
                            bad["components"]["policy"]["ids"].append(groups["policy"][0])
                        elif mutation == "missing":
                            del bad["components"]["policy"]
                        elif mutation == "errored":
                            bad["passed"] = False
                        else:
                            bad["compatibleSnapshot"]["identity.principals"]["count"] = 1
                        attempt_path.write_text(json.dumps(bad), encoding="utf-8")
                        with self.assertRaises(ValueError):
                            recovery.dispatch(
                                args("result-review", recovery.link(bad)), {}, local, local
                            )
                attempt_path.write_bytes(raw)
                # Consumption evidence is mandatory and immutable for result review.
                receipt = local / f"docs/.slice0723-used-{assessment['sha256']}" / "attempt.json"
                receipt_bytes = receipt.read_bytes()
                receipt.write_text("{}", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "attempt-proof"):
                    recovery.dispatch(args("result-review", attempt), {}, local, local / "unused")
                receipt.write_bytes(receipt_bytes)
                policy_bad = json.loads(raw)
                policy_bad["isolatedIdentity"] = {"targetId": "foreign"}
                attempt_path.write_text(json.dumps(policy_bad), encoding="utf-8")
                with self.assertRaises(ValueError):
                    recovery.dispatch(
                        args("result-review", recovery.link(policy_bad)), {}, local, local
                    )
                attempt_path.write_bytes(raw)
                result_review = stage_result("result-review", attempt)
                acceptance = stage_result("accept", result_review)
                path, accepted = recovery.accepted_audit(acceptance["tag"], sources)
                self.assertFalse(accepted["stage10Authorized"])
                self.assertEqual(accepted["candidate02Sources"], failed["sources"])
                with self.assertRaisesRegex(ValueError, "corrective-source-drift"):
                    recovery.accepted_audit(acceptance["tag"], {})

                previous = None
                for index, stage in enumerate(handoff.STAGES[9:], start=10):
                    ns = Namespace(
                        stage=stage,
                        tag=f"unit-stage-{index}",
                        previous=previous,
                        audit_acceptance=acceptance["tag"] if index == 10 else None,
                        policy_config="mock" if stage in handoff.LEGACY else None,
                        authorize_review=stage in handoff.REVIEW,
                        authorize_read_only=stage in handoff.READ | handoff.FIXTURES,
                        authorize_migration=stage in handoff.MIGRATION,
                        authorize_fixtures=stage in handoff.FIXTURES,
                        authorize_legacy_fixture_rebuild=stage in handoff.LEGACY,
                        offline_tag=None,
                        quality_tag=None,
                        foundation_tag=None,
                    )
                    handoff.authorize(ns)
                    result = {
                        "stage": stage,
                        "tag": ns.tag,
                        "sources": sources,
                        "passed": True,
                        "exitCode": 0,
                    }
                    handoff.dispatch(ns, sources, result, local, local / "unused")
                    publish_json(local / "docs" / f"slice-07-2-2-live-{ns.tag}.json", result)
                    previous = ns.tag
                self.assertEqual(
                    result["disposition"], "Owner review required; no acceptance implied"
                )
                path.unlink()
                with self.assertRaises(FileNotFoundError):
                    handoff.predecessor(previous, "closeout", sources)
