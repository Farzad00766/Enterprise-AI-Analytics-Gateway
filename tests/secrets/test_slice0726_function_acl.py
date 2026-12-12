import json
import unittest
from copy import deepcopy

import run_slice0726_recovery as recovery
import slice072_catalog as catalog
import slice0726_execution as execution
from run_slice0723_offline import ROOT
from slice0726_function_acl import acl_entries, function_rows, security_equivalent


class FunctionAclTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.capture = json.loads((ROOT / "docs/slice-07-2-2-live-v725-audit.json").read_bytes())
        cls.actual = cls.capture["state"]["security"]
        cls.expected = catalog.prior()["security"]

    def transposed(self):
        value = deepcopy(self.actual)
        row = next(
            r
            for r in value["projection"]["functions"]
            if r[:2] == ["organization", "valid_identifier"]
        )
        a = "eaag_s041_coordination=X/eaag_s02_migrator"
        b = "eaag_s041_identity_cap=X/eaag_s02_migrator"
        row[7] = row[7].replace(a + "," + b, b + "," + a)
        import hashlib

        value["boundarySha256"] = hashlib.sha256(
            json.dumps(value["projection"], sort_keys=True, default=str).encode()
        ).hexdigest()
        return value

    def test_frozen_discrepancy_passes_actual_comparator_without_raw_changes(self):
        before = deepcopy(self.actual)
        actual = self.transposed()
        catalog.verify_delta(actual, self.expected, temporary=False)
        self.assertTrue(security_equivalent(actual, self.actual))
        self.assertEqual(self.actual, before)

    def test_privilege_identity_grant_option_public_owner_and_duplicates_fail(self):
        for replacement in (
            "",
            "=X/eaag_s02_migrator",
            "extra=X/eaag_s02_migrator",
        ):
            actual = self.transposed()
            row = next(
                r
                for r in actual["projection"]["functions"]
                if r[:2] == ["organization", "valid_identifier"]
            )
            token = "eaag_s041_coordination=X/eaag_s02_migrator"
            row[7] = (
                row[7].replace(token, replacement)
                if replacement
                else row[7].replace("," + token, "")
            )
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                catalog.verify_delta(actual, self.expected, temporary=False)
        for old, new in (
            ("eaag_s041_coordination=X/", "changed=X/"),
            ("eaag_s041_coordination=X/", "eaag_s041_coordination=X*/"),
            ("eaag_s041_coordination=X/eaag_s02_migrator", "eaag_s041_coordination=X/other"),
            ("eaag_s02_migrator=X/", "eaag_s02_migrator=/"),
            (
                "eaag_s041_coordination=X/eaag_s02_migrator",
                "eaag_s041_coordination=X/eaag_s02_migrator,"
                "eaag_s041_coordination=X/eaag_s02_migrator",
            ),
        ):
            actual = self.transposed()
            row = next(
                r
                for r in actual["projection"]["functions"]
                if r[:2] == ["organization", "valid_identifier"]
            )
            row[7] = row[7].replace(old, new)
            with self.subTest(new=new), self.assertRaises(ValueError):
                catalog.verify_delta(actual, self.expected, temporary=False)

    def test_other_projected_function_attributes_are_exact(self):
        for index, value in (
            (2, "other text"),
            (3, "text"),
            (4, "other_owner"),
            (5, True),
            (6, ["search_path=public"]),
        ):
            actual = self.transposed()
            row = next(
                r
                for r in actual["projection"]["functions"]
                if r[:2] == ["organization", "valid_identifier"]
            )
            row[index] = value
            with self.subTest(index=index), self.assertRaises(ValueError):
                catalog.verify_delta(actual, self.expected, temporary=False)

    def test_quoted_and_escaped_identifiers(self):
        item = '"a,b/slash=quote""x\\y"=X*/"grant,or/slash""q"'
        value = "{" + json.dumps(item) + "}"
        self.assertEqual(
            acl_entries(value),
            [
                ("role", 'a,b/slash=quote"x\\y', "X*", 'grant,or/slash"q'),
            ],
        )
        self.assertEqual(acl_entries("{=X/owner}"), [("public", "", "X", "owner")])
        self.assertEqual(acl_entries("{PUBLIC=X/owner}"), [("role", "PUBLIC", "X", "owner")])

    def test_null_empty_duplicates_and_malformed_inputs(self):
        row = ["s", "f", "", "void", "owner", False, None, None]
        empty = row[:]
        empty[7] = "{}"
        self.assertNotEqual(function_rows([row]), function_rows([empty]))
        self.assertEqual(len(acl_entries("{a=X/b,a=X/b}")), 2)
        for value in (
            "",
            "NULL",
            "{NULL}",
            "{a=X/b,}",
            "{a=X/b,,a=X/b}",
            '{"unclosed}',
            "{a=XX/b}",
            "{a=r/b}",
            "{a=X/b/c}",
            "{a=X/}",
            "{=X/b*",
            '{"a=X/b"garbage}',
            "{a=X/b}extra",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                acl_entries(value)
            actual = self.transposed()
            next(
                r
                for r in actual["projection"]["functions"]
                if r[:2] == ["organization", "valid_identifier"]
            )[7] = value
            with self.subTest(comparator=value), self.assertRaises(ValueError):
                catalog.verify_delta(actual, self.expected, temporary=False)
        expected = deepcopy(self.expected)
        next(
            r
            for r in expected["projection"]["functions"]
            if r[:2] == ["organization", "valid_identifier"]
        )[7] = None
        actual = self.transposed()
        next(
            r
            for r in actual["projection"]["functions"]
            if r[:2] == ["organization", "valid_identifier"]
        )[7] = "{}"
        with self.assertRaises(ValueError):
            catalog.verify_delta(actual, expected, temporary=False)

    def test_recovery_and_continuation_use_identical_semantics(self):
        actual = self.transposed()
        isolated = {
            key: deepcopy(self.capture[key])
            for key in ("state", "rowCommitments", "compatibleSnapshot", "v2AuditCommitments")
        }
        canonical = deepcopy(isolated)
        isolated["state"]["security"] = actual
        recovery.exact_policy(isolated, canonical)
        self.assertIs(execution.security_equivalent, security_equivalent)
        self.assertIs(recovery.security_equivalent, security_equivalent)
        groups = execution.partition(sorted(execution.POLICY_IDS), sorted(execution.POLICY_IDS))
        components = {
            name: {
                "ids": ids,
                "outcomes": dict.fromkeys(ids, "passed"),
                "testsRun": len(ids),
                "passedCount": len(ids),
                "passed": True,
                "failures": 0,
                "errors": 0,
                "skips": 0,
            }
            for name, ids in groups.items()
        }
        components["policy"]["targetIdentity"] = {"targetId": "unit"}
        parent = {**canonical, "isolatedIdentity": {"targetId": "unit"}, "isolatedAfter": isolated}
        record = {
            **canonical,
            "postgresqlIds": sorted(execution.POLICY_IDS),
            "offlineIds": [],
            "components": components,
            "isolatedIdentity": {"targetId": "unit"},
            "isolatedBefore": isolated,
            "isolatedAfter": isolated,
            "isolatedAfterObservation": "captured",
            "fixtureBefore": canonical,
            "fixtureAfterObservation": "captured",
        }
        execution.verify_regression("postgresql", record, parent)
