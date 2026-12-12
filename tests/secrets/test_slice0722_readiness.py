import re
import subprocess
import sys
import unittest
from copy import deepcopy
from unittest.mock import Mock, patch

import run_slice072_handoff as handoff
import slice072_catalog as catalog
from run_slice0722_offline import PRECHANGE, ROOT
from slice072_constraints import verify_constraints

DISCOVER = """
import json, os, sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
sys.path.insert(0, 'scripts')
import run_slice072_handoff as h
from run_slice0722_offline import PRECHANGE
from run_slice07_offline import population, suites
baseline = json.loads(PRECHANGE.read_bytes())
stage = sys.argv[1]
original = {'EAAG_SLICE071_RUN_POSTGRESQL': '0', 'EAAG_SLICE999_RUN_POSTGRESQL': '1',
            'EAAG_AUDIT_FIXTURES_AUTHORIZED': '0', 'EAAG_SLICE02_RUN_ID': 'owner-prior'}
os.environ.update(original)
flags = {}
def capture(tests):
    flags.update({k: v for k, v in os.environ.items() if h.fixture_variable(k)})
    seen = population(tests)
    return {'outcomes': dict.fromkeys(seen, 'passed'), 'passed': True}
with TemporaryDirectory(dir=h.ROOT / 'docs') as folder:
    if stage == 'offline':
        from run_slice0721_offline import run_offline
        os.environ['EAAG_SLICE071_RUN_POSTGRESQL'] = '1'
        with patch('run_slice0721_offline.run_population', side_effect=capture):
            report = run_offline(baseline, Path(folder), Path(folder) / 'unused')
        print(json.dumps({'flags':flags, 'pgCount':len(report['postgresqlIds']),
                          'newPG':report['newPostgresqlIds']}))
    else:
        if stage == 'combined':
            with h.fixture_environment(stage):
                baseline['offlineIds'] = population(suites(h.OFFLINE_DIRS))
        with (patch.object(h, 'run_population', side_effect=capture),
              patch.object(h, 'allocate_fixture_namespace') as allocate):
            result = {}
            h.execute_tests(stage, baseline, Path(folder), Path(folder) / 'unused', result)
            assert allocate.call_count == int(stage in h.LEGACY)
        assert all(os.environ[k] == v for k, v in original.items())
        print(json.dumps({'flags':flags, 'reportedPG':result['postgresqlReportedCases'],
                          'ids':result['discoveredTestIds']}))
"""


class FixtureOptInTests(unittest.TestCase):
    def discover(self, stage):
        import json

        process = subprocess.run(
            [sys.executable, "-B", "-c", DISCOVER, stage],
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        return json.loads(process.stdout)

    def test_exact_live_stage_matrix_enables_actual_discovered_postgresql_suites(self):
        from audit_lease_evidence import decode_json

        baseline = decode_json(PRECHANGE.read_bytes())
        pg = set(baseline["postgresqlIds"])
        matrix = {
            "attribution": {"072"},
            "secret": {"072"},
            "audit-policy": {"0521", "06", "063", "064", "064_BARRIER", "072"},
            "postgresql": {
                "02",
                "03",
                "04",
                "041",
                "051",
                "0521",
                "06",
                "063",
                "064",
                "064_BARRIER",
                "071",
                "072",
            },
            "combined": {
                "02",
                "03",
                "04",
                "041",
                "051",
                "0521",
                "06",
                "063",
                "064",
                "064_BARRIER",
                "071",
                "072",
            },
        }
        for stage, opt_ins in matrix.items():
            with self.subTest(stage=stage):
                result = self.discover(stage)
                self.assertEqual(
                    result["flags"],
                    {
                        **{f"EAAG_SLICE{flag}_RUN_POSTGRESQL": "1" for flag in opt_ins},
                        "EAAG_AUDIT_FIXTURES_AUTHORIZED": "1",
                    },
                )
                self.assertGreater(result["reportedPG"], 0)
                if stage in {"postgresql", "combined"}:
                    self.assertEqual(set(result["ids"]) & pg, pg)
                    self.assertEqual(result["reportedPG"], 214)
                    self.assertEqual(
                        sum(
                            name.startswith("test_secret_audit_postgresql.")
                            for name in result["ids"]
                        ),
                        4,
                    )

    def test_offline_discovery_clears_inherited_opt_ins(self):
        result = self.discover("offline")
        self.assertEqual(
            result, {"flags": {"EAAG_SLICE02_RUN_ID": "owner-prior"}, "pgCount": 214, "newPG": []}
        )


class RevisionAwareCatalogTests(unittest.TestCase):
    def test_approved_revision_chooses_exact_verifier_and_cross_revision_fails_closed(self):
        connection = object()
        flags = {
            "directRuntimeTableAccess": False,
            "directRuntimeColumnAccess": False,
            "ownerMemberships": False,
            "publicExecute": False,
        }
        with (
            patch.object(catalog, "revision") as revision,
            patch.object(
                catalog, "verify_barrier_security", return_value=({}, flags)
            ) as historical,
            patch.object(catalog, "verify_attribution_security") as evolved,
        ):
            revision.return_value = catalog.BEFORE
            self.assertEqual(catalog.verify_profile_security(connection, catalog.BEFORE), flags)
            historical.assert_called_once_with(connection)
            evolved.assert_not_called()
            revision.return_value = catalog.AFTER
            self.assertEqual(catalog.verify_profile_security(connection, catalog.AFTER), flags)
            evolved.assert_called_once_with(connection)
            with self.assertRaisesRegex(ValueError, "unexpected-audit-security-profile"):
                catalog.verify_profile_security(connection, catalog.BEFORE)
            historical.assert_called_once()

    def test_evolved_runtime_probe_rejects_direct_column_access(self):
        connection = Mock()
        connection.execute.return_value.scalar_one.side_effect = [False, True]
        with (
            patch.object(catalog, "security_projection", return_value={}),
            patch.object(catalog, "verify_delta"),
            patch.object(catalog, "verify_functions"),
            self.assertRaisesRegex(ValueError, "unexpected-direct-runtime-access"),
        ):
            catalog.verify_attribution_security(connection)

    def test_exact_catalog_delta_rejects_unexpected_membership_and_workspace_predicate(self):
        expected = catalog.prior()["security"]
        current = deepcopy(expected)
        projection = current["projection"]
        for row in projection["schemas"]:
            if row[0] == "organization":
                row[2] = row[2][:-1] + ",eaag_s06_audit_reader=U/eaag_s02_owner}"
        for row in projection["functions"]:
            if row[:2] == ["audit", "integrity_lock"]:
                row[7] = row[7][:-1] + ",eaag_s06_audit_writer=X/eaag_s06_audit_delivery}"
        for name in catalog.FUNCTIONS:
            projection["functions"].append(["audit", name])
            current["functionDefinitionSha256"][f"audit.{name}(text)"] = "mock-body"
        for name in catalog.ACTORS:
            projection["columns"].append(["audit", "events", name, None])
        for row in projection["columns"]:
            if row[:2] == ["organization", "workspaces"] and row[2] in {
                "organization_id",
                "workspace_id",
            }:
                acl = "eaag_s06_audit_reader=r/eaag_s02_owner"
                row[3] = row[3][:-1] + "," + acl + "}" if row[3] else "{" + acl + "}"
        policy = next(
            row[:]
            for row in projection["policies"]
            if row[:3] == ["organization", "workspaces", "workspace_read"]
        )
        policy[2], policy[4] = "audit_workspace_owner_read", "{eaag_s06_audit_reader}"
        projection["policies"].append(policy)
        catalog.verify_delta(current, expected, temporary=False)
        unreviewed = deepcopy(current)
        unreviewed["projection"]["memberships"].append(
            ["eaag_s06_audit_writer", "eaag_s06_audit", False, True, True]
        )
        with self.assertRaisesRegex(ValueError, "unapproved-catalog-delta"):
            catalog.verify_delta(unreviewed, expected, temporary=False)
        policy[6] = "true"
        with self.assertRaisesRegex(ValueError, "unexpected-workspace-rls-predicate"):
            catalog.verify_delta(current, expected, temporary=False)

    def test_attribution_constraints_reject_meaningful_expression_drift(self):
        source = catalog.SQL.read_text(encoding="utf-8")
        expressions = dict(
            re.findall(r"ALTER TABLE audit\.events ADD CONSTRAINT (\w+) CHECK (.*?);", source, re.S)
        )
        identifier = "audit_actor_identifier_check"
        pair = "audit_actor_model_check"
        rendered = re.sub(
            r" IN\s*(\([^()]*\))",
            lambda match: " = ANY (ARRAY["
            + re.sub(r"('[^']+')", r"\1::text", match[1][1:-1])
            + "]::text[])",
            expressions[identifier],
        ).replace("initiating_principal_id ~", "(initiating_principal_id)::text ~")

        def rows(first, second, *, validated=True):
            return [
                (identifier, "c", validated, True, False, 0, 0, first),
                (pair, "c", True, True, False, 0, 0, second),
            ]

        verify_constraints(rows(rendered, expressions[pair]), source)
        for mutation in (
            rows(rendered, expressions[pair].replace("<>", "=")),
            rows(rendered, expressions[pair].replace(" OR ", " AND ")),
            rows(rendered.replace("runtime-identity", "unreviewed"), expressions[pair]),
            rows(rendered, expressions[pair], validated=False),
        ):
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                verify_constraints(mutation, source)


def snapshot(*names, v2=None):
    rows = {name: 1 for name in names}
    return {
        "state": {"security": {"boundary": "accepted"}, "sequence": [7, True]},
        "rowCommitments": {"audit.events": rows},
        "v2AuditCommitments": v2 or {},
        "compatibleSnapshot": {"identity.installation": {"digest": "installation"}},
    }


class FixtureStageEvidenceTests(unittest.TestCase):
    def exercise(self, after, *, before=None, fail=False, bad_tests=False):
        original = snapshot("historic")
        predecessor = snapshot("historic", "earlier")
        result = {}

        def run(*args):
            evidence = args[-1]
            evidence.update(
                testRunStarted=True, testResult={"passed": not bad_tests, "testsRun": 1}
            )
            if fail:
                raise RuntimeError("controlled-test-error")

        with (
            patch.object(
                handoff, "read_database", side_effect=[before or predecessor, after]
            ) as read,
            patch.object(handoff, "execute_tests", side_effect=run) as execute,
        ):
            try:
                handoff.fixture_stage(
                    "secret", predecessor, original, predecessor, result, None, None
                )
            except (ValueError, RuntimeError) as error:
                return result, read.call_count, execute.call_count, str(error)
        return result, read.call_count, execute.call_count, None

    def test_successful_fixture_stage_publishes_next_predecessor_and_both_preservation_checks(self):
        after = snapshot("historic", "earlier", "new", v2={"full-actor-digest": 1})
        result, reads, executions, error = self.exercise(after)
        self.assertIsNone(error)
        self.assertEqual((reads, executions), (2, 1))
        self.assertEqual(result["fixtureAfterObservation"], "captured")
        self.assertEqual({key: result[key] for key in handoff.CAPTURE_KEYS}, after)
        self.assertTrue(
            result["fixtureAfterPreservation"]["predecessor"]["audit.events"]["preserved"]
        )

    def test_fixture_refuses_mutation_before_discovery_on_predecessor_drift(self):
        result, reads, executions, error = self.exercise(snapshot(), before=snapshot("historic"))
        self.assertEqual((reads, executions), (1, 0))
        self.assertEqual(error, "historical-record-digest-mismatch")
        self.assertIn("fixtureBefore", result)

    def test_failed_tests_retain_result_and_capture_partial_after_state(self):
        after = snapshot("historic", "earlier", "new")
        for crash in (False, True):
            with self.subTest(crash=crash):
                result, reads, executions, error = self.exercise(after, fail=crash, bad_tests=True)
                self.assertEqual((reads, executions), (2, 1))
                self.assertTrue(error)
                self.assertFalse(result["testResult"]["passed"])
                self.assertEqual(result["fixtureAfterObservation"], "captured")

    def test_failed_after_observation_is_separate_from_successful_test_results(self):
        result, reads, executions, error = self.exercise(RuntimeError("read failed"))
        self.assertEqual((reads, executions), (2, 1))
        self.assertEqual(error, "fixture-after-state-not-verified")
        self.assertTrue(result["testResult"]["passed"])
        self.assertEqual(result["fixtureAfterObservation"], "unavailable")

    def test_preceding_stage_full_actor_mutation_is_rejected_with_unchanged_legacy_digest(self):
        before = snapshot("historic", v2={"previous-actor": 1})
        after = snapshot("historic", v2={"substituted-actor": 1})
        with self.assertRaisesRegex(ValueError, "historical-record-digest-mismatch"):
            handoff.preservation(before, after, legacy_rebuild=True)
