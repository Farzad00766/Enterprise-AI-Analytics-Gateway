import unittest
from dataclasses import FrozenInstanceError, replace

from eaag_domain.errors import InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.policy import (
    Expression,
    Facts,
    Obligation,
    Operand,
    PolicyRevision,
    Truth,
    action_permission,
    evaluate_expression,
    validate_expression,
)
from eaag_domain.values import ResourceReference
from eaag_policy_engine.administration import expression_from_contract, validate_candidate
from policy_fixtures import attr, equality, fixture, literal


class PolicyDomainTests(unittest.TestCase):
    def test_identity_and_owner_validation(self):
        d = fixture().definition
        for changes in (
            {"policy_id": "Bad"},
            {"owner": None},
            {"scope": Scope("platform")},
            {"scope": None},
            {"rules": ()},
        ):
            with self.subTest(changes=tuple(changes)), self.assertRaises(InvalidValue):
                replace(d, **changes)

    def test_duplicate_rules_and_unknown_effect_rejected(self):
        d = fixture().definition
        for rules in ((d.rules[0], d.rules[0]), (replace(d.rules[0], effect="allow"),)):
            with self.assertRaises(InvalidValue):
                replace(d, rules=rules)

    def test_unknown_action_and_no_wildcards(self):
        f = fixture()
        for action in ("query.execute", "analytics.execute", "membership.*", "resource.read"):
            with self.subTest(action=action), self.assertRaises(InvalidValue):
                replace(f.definition, rules=(replace(f.rule, actions=(action,)),))

    def test_existing_action_mapping_only(self):
        self.assertEqual(action_permission("membership.edit", fixture().scope), "membership.manage")
        with self.assertRaises(InvalidValue):
            action_permission("membership.edit", fixture(workspace=True).scope)

    def test_rule_target_uniqueness_and_types(self):
        f = fixture()
        for change in (
            {"subjects": ("alice", "alice")},
            {"actions": ["membership.edit"]},
            {"resources": ("*",)},
            {"rule_id": "Bad"},
        ):
            with self.assertRaises(InvalidValue):
                replace(f.definition, rules=(replace(f.rule, **change),))

    def test_revision_and_definition_are_immutable(self):
        f = fixture()
        with self.assertRaises(FrozenInstanceError):
            f.revision.definition = None
        with self.assertRaises(FrozenInstanceError):
            f.definition.rules = ()
        with self.assertRaises(InvalidValue):
            PolicyRevision(f.definition, ResourceReference("different", "v1"))

    def test_bounded_validation_findings(self):
        f = fixture()
        result = validate_candidate(f.definition, ResourceReference("different", "v1"))
        self.assertIsNone(result.revision)
        self.assertEqual(result.findings, ("invalid-or-unsupported-policy",))
        self.assertEqual(validate_candidate(f.definition, f.revision.reference).findings, ())

    def test_unknown_attribute_namespace_and_type_rejected(self):
        for args in (
            ("attribute", "string", "data", "row"),
            ("attribute", "string", "subject", "roles"),
            ("attribute", "boolean", "subject", "organizationId"),
        ):
            with self.assertRaises(InvalidValue):
                Operand(*args)

    def test_literal_types_no_coercion(self):
        for kind, value in (
            ("integer", True),
            ("boolean", "true"),
            ("string", ""),
            ("decimal", "1.0"),
            ("string-list", ["a"]),
            ("integer", 2**63),
            ("string", "x" * 513),
            ("string-list", ("x",) * 257),
        ):
            with self.subTest(kind=kind), self.assertRaises(InvalidValue):
                literal(value, kind)

    def test_literal_boundary_values(self):
        for kind, value in (
            ("integer", -(2**63)),
            ("integer", 2**63 - 1),
            ("string", "x" * 512),
            ("string-list", ("x",) * 256),
            ("string-list", ()),
            ("boolean", False),
        ):
            self.assertEqual(literal(value, kind).value, value)

    def test_operators_and_arity_are_closed(self):
        for node in (
            Expression("gt", (literal(1, "integer"), literal(0, "integer"))),
            Expression("and", children=(equality(),)),
            Expression("eval"),
            Expression("not", children=(equality(), equality())),
            Expression("eq", (literal("x"),)),
        ):
            with self.assertRaises(InvalidValue):
                validate_expression(node)

    def test_operator_operand_type_validation(self):
        for node in (
            Expression("eq", (literal("1"), literal(1, "integer"))),
            Expression("in", (literal(1, "integer"), literal(("1",), "string-list"))),
            Expression("in", (literal("x"), literal("y"))),
        ):
            with self.assertRaises(InvalidValue):
                validate_expression(node)

    def test_expression_depth_boundaries(self):
        node = equality()
        for _ in range(15):
            node = Expression("not", children=(node,))
        self.assertEqual(validate_expression(node), 16)
        with self.assertRaises(InvalidValue):
            validate_expression(Expression("not", children=(node,)))

    def test_total_nodes_and_boolean_width(self):
        leaf = equality()
        wide = Expression("and", children=(leaf,) * 32)
        with self.assertRaises(InvalidValue):
            validate_expression(Expression("and", children=(wide,) * 8))
        with self.assertRaises(InvalidValue):
            validate_expression(Expression("or", children=(leaf,) * 33))
        exact = Expression(
            "and", children=(wide,) * 7 + (Expression("and", children=(leaf,) * 23),)
        )
        self.assertEqual(validate_expression(exact), 256)

    def test_total_policy_work_and_rule_limit(self):
        f = fixture()
        with self.assertRaises(InvalidValue):
            replace(f.definition, rules=(replace(f.rule, conditions=(equality(),) * 257),))
        with self.assertRaises(InvalidValue):
            replace(
                f.definition, rules=tuple(replace(f.rule, rule_id=f"rule-{i}") for i in range(33))
            )

    def test_mutable_expression_children_rejected(self):
        with self.assertRaises(InvalidValue):
            validate_expression(Expression("not", children=[equality()]))

    def test_obligation_parameters_scope_and_points(self):
        scope = fixture().scope
        for kind, value in (
            ("max-rows", True),
            ("max-rows", 0),
            ("max-rows", 10001),
            ("row-filter", 1),
            ("unknown", 1),
        ):
            with self.assertRaises(InvalidValue):
                Obligation(kind, value, scope)
        for points in ((), ("result-manager", "result-manager"), ("unknown",)):
            with self.assertRaises(InvalidValue):
                Obligation("max-rows", 1, scope, points)
        self.assertEqual(Obligation("max-rows", 10000, scope).value, 10000)

    def test_obligation_composition_and_foreign_scope_rejected(self):
        f = fixture()
        obligation = Obligation("max-rows", 1, f.scope)
        for obligations in (
            (obligation, obligation),
            (Obligation("max-rows", 1, fixture(workspace=True).scope),),
        ):
            with self.assertRaises(InvalidValue):
                replace(f.definition, rules=(replace(f.rule, obligations=obligations),))

    def test_deny_obligations_unsupported(self):
        f = fixture()
        with self.assertRaises(InvalidValue):
            replace(
                f.definition,
                rules=(
                    replace(
                        f.rule, effect="deny", obligations=(Obligation("max-rows", 1, f.scope),)
                    ),
                ),
            )

    def test_contract_parser_rejects_unknown_fields_and_code(self):
        for value in (
            {"op": "exec", "arg": "secret"},
            {"op": [], "arg": {}},
            {"op": "exists", "operand": {}, "extra": True},
            {"op": "and", "args": []},
        ):
            with self.assertRaises(InvalidValue):
                expression_from_contract(value)

    def test_contract_parser_bounded_before_recursive_allocation(self):
        node = {"op": "exists", "operand": {"kind": "literal", "valueType": "string", "value": "x"}}
        for _ in range(100):
            node = {"op": "not", "arg": node}
        with self.assertRaises(InvalidValue):
            expression_from_contract(node)


class ExpressionTests(unittest.TestCase):
    def test_equality_inequality_membership_positive_negative(self):
        for op, right, expected in (
            ("eq", literal("a"), Truth.TRUE),
            ("ne", literal("a"), Truth.FALSE),
            ("in", literal(("a", "b"), "string-list"), Truth.TRUE),
            ("not_in", literal(("b",), "string-list"), Truth.TRUE),
        ):
            self.assertEqual(
                evaluate_expression(Expression(op, (literal("a"), right)), Facts(())), expected
            )

    def test_boolean_nested_expressions(self):
        yes = Expression("eq", (literal(True, "boolean"), literal(True, "boolean")))
        no = Expression("not", children=(yes,))
        self.assertEqual(
            evaluate_expression(Expression("and", children=(yes, no)), Facts(())), Truth.FALSE
        )
        self.assertEqual(
            evaluate_expression(Expression("or", children=(no, yes)), Facts(())), Truth.TRUE
        )

    def test_missing_and_null_comparisons_are_indeterminate(self):
        for facts in (Facts(()), Facts((("subject", "workspaceId", None),))):
            for op in ("eq", "ne", "in", "not_in"):
                right = literal(("x",), "string-list") if op in {"in", "not_in"} else literal("x")
                self.assertEqual(
                    evaluate_expression(Expression(op, (attr("workspaceId"), right)), facts),
                    Truth.UNKNOWN,
                )

    def test_negation_or_cannot_hide_missing_facts(self):
        missing = Expression("eq", (attr("workspaceId"), literal("x")))
        yes = Expression("eq", (literal("x"), literal("x")))
        for node in (
            Expression("not", children=(missing,)),
            Expression("or", children=(yes, missing)),
            Expression("and", children=(missing, yes)),
        ):
            self.assertEqual(evaluate_expression(node, Facts(())), Truth.UNKNOWN)

    def test_presence_is_explicit_nonnull(self):
        node = Expression("exists", (attr("workspaceId"),))
        for facts, expected in (
            (Facts(()), Truth.FALSE),
            (Facts((("subject", "workspaceId", None),)), Truth.FALSE),
            (Facts((("subject", "workspaceId", "ws-a"),)), Truth.TRUE),
        ):
            self.assertEqual(evaluate_expression(node, facts), expected)

    def test_bad_fact_types_duplicates_and_unknowns_rejected(self):
        for values in (
            (("subject", "workspaceId", True),),
            (("subject", "workspaceId", "x"),) * 2,
            (("subject", "injectedAdmin", True),),
        ):
            with self.assertRaises(InvalidValue):
                Facts(values)
