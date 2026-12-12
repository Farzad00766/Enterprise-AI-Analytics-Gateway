import os
import unittest
from argparse import Namespace
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, Mock, patch

# Test helper is deliberately outside packages/production composition.
import policy_session_fixture as sessions
import run_slice072_handoff as handoff
import run_slice0727_recovery as recovery
import slice0726_execution as execution
from audit_lease_evidence import publish_json
from eaag_domain.governance import Scope
from eaag_domain.identity import AccountStatus, Credential, Principal, SecretText
from eaag_domain.values import ConcurrencyVersion, OrganizationId, ResourceName
from eaag_identity_adapters.security import OpaqueTokens


class SessionFixtureTests(unittest.TestCase):
    def prepare_fixture(
        self, *, bad_credential=False, foreign=False, disabled=False, missing=False
    ):
        fixture = MagicMock()
        target = Mock()
        engines = {
            key: Mock(url=object()) for key in ("identity", "context", "coordination", "platform")
        }
        target.connection.side_effect = lambda key: Mock(parsed=lambda: engines[key].url)
        case = Mock(
            engines=engines,
            _testMethodName="test_real_resolver_allows_only_composed_synthetic_result",
        )
        case.id.return_value = sorted(execution.POLICY_IDS)[0]
        fixture.tokens = OpaqueTokens()
        fixture.scope = Scope("organization", OrganizationId("policy-unit"))
        tx = MagicMock()
        fixture.identity.begin.return_value.__enter__.return_value = tx
        tx.run.return_value.scalar_one.return_value = datetime.now(UTC)

        def seed(run, alice, bob):
            reference = alice if foreign else bob
            tx.principal.return_value = Principal(
                reference,
                ResourceName("Synthetic"),
                AccountStatus.DISABLED if disabled else AccountStatus.ACTIVE,
                ConcurrencyVersion(1),
            )
            tx.credential.return_value = Credential(
                bob.principal_id, SecretText("not-exported"), 1, bad_credential
            )
            if missing:
                tx.credential.return_value = None

        fixture.seed.side_effect = seed
        return fixture, target, case, tx

    def test_consecutive_cases_create_independent_committed_sessions_without_login(self):
        ids, digests = [], []
        for _ in range(2):
            fixture, target, case, tx = self.prepare_fixture()
            with (
                patch.object(sessions, "current_target", return_value=target),
                patch.object(
                    sessions.context_pg.fixtures, "CoordinationPostgresTests", return_value=fixture
                ),
                patch.dict(os.environ, {"EAAG_AUDIT_FIXTURES_AUTHORIZED": "1"}),
            ):
                sessions.prepare(case)
            tx.commit_isolated.assert_called_once()
            tx.reserve.assert_not_called()
            fixture.bootstrap_service.assert_not_called()
            fixture.reset.assert_not_called()
            session = tx.add_session.call_args.args[0]
            self.assertEqual(session.principal_id, case.bob.principal_id)
            self.assertLess(session.context.authenticated_at, session.idle_expires_at)
            ids.append((case.bob.principal_id, session.context.session_id))
            digests.append(session.digest)
            self.assertEqual(tx.run.call_args.args, ("SELECT transaction_timestamp()",))
        self.assertNotEqual(ids[0], ids[1])
        self.assertNotEqual(digests[0], digests[1])

    def test_authority_target_and_case_are_checked_before_writes(self):
        for failure in ("authority", "target", "case"):
            fixture, target, case, tx = self.prepare_fixture()
            if failure == "case":
                case.id.return_value = "foreign-test"
            if failure == "target":
                target.connection.side_effect = lambda _: Mock(parsed=lambda: "foreign-target")
            with (
                patch.object(sessions, "current_target", return_value=target),
                patch.object(
                    sessions.context_pg.fixtures, "CoordinationPostgresTests", return_value=fixture
                ),
                patch.dict(
                    os.environ,
                    {"EAAG_AUDIT_FIXTURES_AUTHORIZED": "0" if failure == "authority" else "1"},
                ),
                self.assertRaises(ValueError),
            ):
                sessions.prepare(case)
            fixture.seed.assert_not_called()
            tx.add_session.assert_not_called()

    def test_foreign_principal_and_revoked_credentials_are_rejected(self):
        for option in (
            {"foreign": True},
            {"bad_credential": True},
            {"disabled": True},
            {"missing": True},
        ):
            fixture, target, case, tx = self.prepare_fixture(**option)
            with (
                patch.object(sessions, "current_target", return_value=target),
                patch.object(
                    sessions.context_pg.fixtures, "CoordinationPostgresTests", return_value=fixture
                ),
                patch.dict(os.environ, {"EAAG_AUDIT_FIXTURES_AUTHORIZED": "1"}),
                self.assertRaisesRegex(ValueError, "prerequisite"),
            ):
                sessions.prepare(case)
            tx.commit_isolated.assert_not_called()


class Stage10RecoveryTests(unittest.TestCase):
    def test_legacy_rebuild_consent_is_required_only_for_the_full_attempt(self):
        with (
            patch.object(recovery, "verify_inputs") as inputs,
            patch.object(recovery, "load_target") as target,
            patch.object(handoff, "read_database") as canonical,
            patch.object(recovery, "read_policy") as isolated,
            patch.object(recovery, "receipt_path") as receipt,
            patch.object(recovery, "execute") as execute,
        ):
            for stage, required in recovery.CONSENT.items():
                flags = set(required) ^ {"legacy-fixture-rebuild"}
                ns = Namespace(
                    stage=stage,
                    **{
                        f"authorize_{flag.replace('-', '_')}": flag in flags
                        for flag in recovery.AUTHORIZATION_FLAGS
                    },
                )
                with (
                    self.subTest(stage=stage),
                    self.assertRaisesRegex(ValueError, "unexpected-stage10-authority"),
                ):
                    recovery.dispatch(ns, {}, None, None)
            for operation in (inputs, target, canonical, isolated, receipt, execute):
                operation.assert_not_called()

    def test_policy_repeat_rejects_even_additive_canonical_change(self):
        _, canonical, isolated, _ = recovery.historical()
        after = deepcopy(canonical)
        after["state"]["sequence"][0] += 1
        after["v2AuditCommitments"]["f" * 64] = 1
        evidence = {}

        def finish(stage, reviewed, scratch, companion, evidence, **kwargs):
            self.assertTrue(kwargs["only_policy"])
            evidence["testRunStarted"] = True

        with (
            patch.object(handoff, "read_database", side_effect=[canonical, after]),
            patch.object(recovery, "execute", side_effect=finish),
            self.assertRaisesRegex(ValueError, "policy-repeat-canonical-after-unverified"),
        ):
            recovery.run_policy_repeat(canonical, isolated, None, {}, evidence, None, None)
        self.assertEqual(evidence["fixtureAfterFailure"], "policy-repeat-mutated-canonical-target")

    def test_frozen_discrepancy_is_derived_not_waived(self):
        failed, canonical, isolated, discrepancy = recovery.historical()
        self.assertEqual(discrepancy["missing"], recovery.MISSING)
        self.assertEqual(discrepancy["added"], recovery.ADDED)
        self.assertFalse(discrepancy["originalPreservationPassed"])
        self.assertEqual(discrepancy["attribution"], "unresolved")
        with self.assertRaises(ValueError):
            execution.preserve_policy(failed["isolatedBefore"], isolated)
        execution.preserve_policy(isolated, isolated)
        changed = deepcopy(isolated)
        changed["rowCommitments"]["identity.sessions"].pop(
            next(iter(changed["rowCommitments"]["identity.sessions"]))
        )
        with self.assertRaises(ValueError):
            execution.preserve_policy(isolated, changed)

    def test_actual_dispatch_recovery_repeat_and_closeout(self):
        _, sources = recovery.verify_inputs()
        old, canonical, isolated, discrepancy = recovery.historical()
        review_data = {
            "offlineIds": old["offlineIds"],
            "postgresqlIds": old["postgresqlIds"],
            "offlineEvidence": {"unit": "bound"},
        }
        context = {
            **review_data,
            "sources": sources,
            "originalSources": old["originalSources"],
            "preflightTag": old["preflightTag"],
            "verifiedTag": old["verifiedTag"],
            "isolatedIdentity": old["isolatedIdentity"],
            "historicalDiscrepancy": discrepancy,
        }
        fixture_table = "s04_test.audit_intents"
        full_after = deepcopy(canonical)
        replaced = dict.fromkeys((f"{index:064x}" for index in range(1, 6)), 1)
        self.assertEqual(sum(canonical["rowCommitments"][fixture_table].values()), 5)
        self.assertFalse(replaced.keys() & canonical["rowCommitments"][fixture_table].keys())
        full_after["rowCommitments"][fixture_table] = replaced
        for snapshot in (full_after["compatibleSnapshot"], full_after["state"]["snapshot"]):
            snapshot[fixture_table]["sha256"] = recovery.canonical_sha(replaced)
        current = canonical

        def args(stage, previous=None):
            return Namespace(
                stage=stage,
                tag="unit-" + stage,
                previous=previous["tag"] if previous else None,
                previous_sha=previous["sha256"] if previous else None,
                reviewed_source_sha=recovery.canonical_sha(sources),
                attempt_tag="unit-attempt" if stage == "approve" else None,
                repeat_tag="unit-repeat" if stage == "approve" else None,
                policy_config="not-read"
                if stage in {"assess", "attempt", "repeat", "accept"}
                else None,
                accept_unresolved_attribution=stage == "dispose",
                **{
                    f"authorize_{f.replace('-', '_')}": f in recovery.CONSENT[stage]
                    for f in recovery.AUTHORIZATION_FLAGS
                },
            )

        def executor(stage, reviewed, scratch, companion, evidence, **kwargs):
            nonlocal current
            if stage == "postgresql" and not kwargs.get("only_policy"):
                current = full_after
            ids = old["postgresqlIds"] + (reviewed["offlineIds"] if stage == "combined" else [])
            selected = execution.partition(
                sorted(execution.POLICY_IDS) if kwargs.get("only_policy") else ids,
                old["postgresqlIds"],
            )
            components = {}
            for name, ids in selected.items():
                components[name] = {
                    "ids": ids,
                    "outcomes": dict.fromkeys(ids, "passed"),
                    "testsRun": len(ids),
                    "passedCount": len(ids),
                    "passed": True,
                    "failures": 0,
                    "errors": 0,
                    "skips": 0,
                    "componentTag": evidence.get("componentTags", {}).get(name, "unit:" + name),
                }
            components["policy"]["targetIdentity"] = old["isolatedIdentity"]
            evidence.update(
                testRunStarted=True,
                testRunCompleted=True,
                testResult={"passed": True},
                isolatedIdentity=old["isolatedIdentity"],
                isolatedBefore=isolated,
                isolatedAfter=isolated,
                isolatedAfterObservation="captured",
                components=components,
            )

        with TemporaryDirectory() as folder:
            local = Path(folder)
            (local / "docs").mkdir()
            real_predecessor = handoff.predecessor

            def predecessor(tag, expected, sources, **kwargs):
                if expected in {"preflight", "verify"}:
                    return Path(__file__), canonical
                return real_predecessor(tag, expected, sources, **kwargs)

            with (
                patch.object(handoff, "ROOT", local),
                patch.object(recovery, "ROOT", local),
                patch.object(recovery.audit, "ROOT", local),
                patch.object(recovery, "context_for", return_value=(context, canonical, isolated)),
                patch.object(handoff, "offline_review", return_value=review_data),
                patch.object(handoff, "read_database", side_effect=lambda *a: deepcopy(current)),
                patch.object(
                    recovery, "load_target", return_value=Mock(identity=old["isolatedIdentity"])
                ),
                patch.object(recovery, "read_policy", return_value=isolated),
                patch.object(recovery, "execute", side_effect=executor),
                patch.object(handoff, "predecessor", side_effect=predecessor),
                patch(
                    "slice0726_target.load_target",
                    return_value=Mock(identity=old["isolatedIdentity"]),
                ),
                patch.object(execution, "execute", side_effect=executor),
                patch.object(handoff, "ledger", side_effect=lambda expected: expected),
            ):
                previous = None
                for stage in recovery.STAGES:
                    ns = args(stage, previous)
                    result = {
                        "stage": stage,
                        "tag": ns.tag,
                        "kind": recovery.KINDS[stage],
                        "consent": list(recovery.CONSENT[stage]),
                        "stage11Authorized": False,
                        "passed": True,
                        "exitCode": 0,
                    }
                    if stage in {"attempt", "repeat"}:
                        with (
                            patch.object(
                                recovery,
                                "load_target",
                                return_value=Mock(identity={"targetId": "foreign"}),
                            ),
                            self.assertRaisesRegex(ValueError, "target-substitution"),
                        ):
                            recovery.dispatch(ns, {}, local, local / "unused")
                    recovery.dispatch(ns, result, local, local / "companion")
                    publish_json(recovery.path_for(stage, ns.tag), result)
                    previous = recovery.ref(result)
                    if stage in {"attempt", "repeat"}:
                        with self.assertRaises(FileExistsError):
                            recovery.dispatch(ns, {}, local, local / "unused")
                        for mutation in (
                            "missing-component",
                            "failed",
                            "throttle",
                            "tag",
                            "consent",
                        ):
                            bad_result = deepcopy(result)
                            if mutation == "missing-component":
                                del bad_result["components"]["policy"]
                            elif mutation == "failed":
                                bad_result["testRunCompleted"] = False
                            elif mutation == "tag":
                                bad_result["componentTags"]["policy"] = "foreign"
                            elif mutation == "consent":
                                bad_result["consent"] = (
                                    list(recovery.CONSENT["repeat"])
                                    if stage == "attempt"
                                    else list(recovery.CONSENT["attempt"])
                                )
                            else:
                                bad_result["isolatedAfter"]["rowCommitments"]["identity.throttles"][
                                    "unapproved"
                                ] = 1
                            with (
                                self.subTest(stage=stage, mutation=mutation),
                                self.assertRaises((ValueError, KeyError)),
                            ):
                                recovery.execution_proof(
                                    bad_result,
                                    context,
                                    canonical,
                                    isolated,
                                    repeat=stage == "repeat",
                                )
                    if stage == "attempt":
                        self.assertEqual(
                            result["fixtureAfterPreservation"]["baseline"][fixture_table][
                                "reviewedFixtureRowsRebuilt"
                            ],
                            5,
                        )
                        lost = deepcopy(result)
                        rows = lost["rowCommitments"]["audit.events"]
                        del rows[next(iter(rows))]
                        with self.assertRaisesRegex(
                            ValueError, "historical-record-digest-mismatch"
                        ):
                            recovery.execution_proof(lost, context, canonical, isolated)
                    if stage == "repeat":
                        self.assertEqual(result["fixtureBefore"], full_after)
                        self.assertEqual(recovery.capture_fields(result), full_after)
                        self.assertEqual(result["components"]["canonical"]["ids"], [])
                    if stage == "dispose":
                        bad = args(stage, previous)
                        bad.accept_unresolved_attribution = False
                        with self.assertRaises(ValueError):
                            recovery.authorize(bad)
                _, accepted = recovery.accepted_postgresql(previous["tag"], sources)
                self.assertTrue(accepted["repeatabilityProven"])
                self.assertFalse(accepted["stage11Authorized"])
                self.assertEqual(recovery.capture_fields(accepted), full_after)
                previous_tag = None
                for stage in handoff.STAGES[10:]:
                    ns = Namespace(
                        stage=stage,
                        tag="unit-cont-" + stage,
                        previous=previous_tag,
                        postgresql_acceptance=previous["tag"] if stage == "combined" else None,
                        policy_config="not-read" if stage == "combined" else None,
                        offline_tag=None,
                        quality_tag=None,
                        foundation_tag=None,
                        authorize_review=stage in handoff.REVIEW,
                        authorize_read_only=stage in handoff.READ | handoff.FIXTURES,
                        authorize_migration=stage in handoff.MIGRATION,
                        authorize_fixtures=stage in handoff.FIXTURES,
                        authorize_legacy_fixture_rebuild=stage in handoff.LEGACY,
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
                    previous_tag = ns.tag
                handoff.predecessor(previous_tag, "closeout", sources)
                self.assertEqual(
                    result["disposition"], "Owner review required; no acceptance implied"
                )
                recovery.path_for("accept", previous["tag"]).unlink()
                with self.assertRaises(FileNotFoundError):
                    handoff.predecessor(previous_tag, "closeout", sources)
