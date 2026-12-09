import json
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from eaag_domain.policy import Expression, Obligation
from eaag_policy_engine.administration import expression_from_contract
from eaag_policy_engine.mapping import (
    decision_contract,
    expression_contract,
    obligation_contract,
    policy_contract,
)
from jsonschema import Draft202012Validator, FormatChecker
from policy_fixtures import attr, fixture, issue, literal
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[2]


class PolicyContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = Registry()
        cls.schemas = {}
        for path in (ROOT / "schemas").rglob("*.json"):
            data = json.loads(path.read_text())
            if "$id" not in data:
                continue
            cls.schemas[path.relative_to(ROOT / "schemas").as_posix()] = data
            cls.registry = cls.registry.with_resource(data["$id"], Resource.from_contents(data))

    def validator(self, name, fragment=""):
        return Draft202012Validator(
            {"$ref": self.schemas[name]["$id"] + fragment},
            registry=self.registry,
            format_checker=FormatChecker(),
        )

    def test_normalized_allow_and_all_nonallow_outcomes_match_canonical_response(self):
        for f in (
            fixture(),
            fixture(effect="deny"),
            fixture(conditions=(Expression("eq", (attr("workspaceId"), literal("x"))),)),
        ):
            mapped = decision_contract(issue(f)[1])
            self.validator("policies/decision.schema.json", "#/$defs/Response").validate(mapped)
            self.assertFalse(
                {"token", "digest", "authentication", "actor", "versions"} & mapped.keys()
            )
        f = fixture(conditions=(Expression("eq", (literal("x"), literal("y"))),))
        self.assertEqual(decision_contract(issue(f)[1])["effect"], "not-applicable")
        self.validator("policies/decision.schema.json", "#/$defs/Response").validate(
            decision_contract(issue(f)[1])
        )
        f = fixture()
        with patch.object(f.evaluator, "evaluate", side_effect=RuntimeError("synthetic")):
            mapped = decision_contract(issue(f)[1])
        self.assertEqual(mapped["effect"], "evaluation-failure")
        self.validator("policies/decision.schema.json", "#/$defs/Response").validate(mapped)

    def test_obligation_and_policy_mapping_are_schema_valid(self):
        f = fixture()
        obligation = Obligation("max-rows", 1, f.scope)
        definition = replace(f.definition, rules=(replace(f.rule, obligations=(obligation,)),))
        self.validator("policies/policy.schema.json").validate(policy_contract(definition))
        self.validator("policies/decision.schema.json", "#/$defs/Obligation").validate(
            obligation_contract(obligation)
        )

    def test_supported_expression_roundtrip_matches_existing_grammar(self):
        node = Expression(
            "not", children=(Expression("eq", (attr("organizationId"), literal("org-a"))),)
        )
        mapped = expression_contract(node)
        self.validator("policies/expression.schema.json").validate(mapped)
        self.assertEqual(expression_from_contract(mapped), node)

    def test_unknown_obligation_and_invalid_literal_examples_stay_invalid(self):
        invalid = obligation_contract(Obligation("max-rows", 1, fixture().scope))
        invalid["type"] = "unregistered"
        self.assertFalse(
            self.validator("policies/decision.schema.json", "#/$defs/Obligation").is_valid(invalid)
        )
        expression = {
            "op": "eq",
            "left": {"kind": "literal", "valueType": "integer", "value": "1"},
            "right": {"kind": "literal", "valueType": "integer", "value": 1},
        }
        self.assertFalse(self.validator("policies/expression.schema.json").is_valid(expression))

    def test_historical_request_and_response_examples_unchanged_and_valid(self):
        for name, fragment in (
            ("decision-request.json", "#/$defs/Request"),
            ("decision-response.json", "#/$defs/Response"),
        ):
            value = json.loads((ROOT / "examples/policies" / name).read_text())
            self.validator("policies/decision.schema.json", fragment).validate(value)

    def test_internal_administrative_action_has_no_fabricated_public_request_mapping(self):
        f = fixture()
        actions = self.schemas["policies/decision.schema.json"]["$defs"]["Request"]["properties"][
            "action"
        ]["enum"]
        self.assertNotIn(f.request.action, actions)
        # This is an explicit known contract gap, not an undocumented wire extension.
        self.assertIn("query.execute", actions)
