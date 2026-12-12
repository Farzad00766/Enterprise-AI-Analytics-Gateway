"""Structural contract regression tests, not runtime policy/SQL isolation tests."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://schemas.example.invalid/eaag/v1alpha1/"


class HardeningContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        schemas = [json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "schemas").rglob("*.schema.json")]
        cls.registry = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in schemas)

    def read(self, path):
        return json.loads((ROOT / path).read_text(encoding="utf-8"))

    def errors(self, target, instance):
        path, marker, fragment = target.partition("#")
        identifier = self.read(f"schemas/{path}")["$id"]
        validator = Draft202012Validator(
            {"$ref": identifier + marker + fragment},
            registry=self.registry, format_checker=FormatChecker(),
        )
        return list(validator.iter_errors(instance))

    def reject_change(self, target, example, path, value=None, delete=False):
        instance = self.read(example)
        self.assertFalse(self.errors(target, instance), "Positive fixture must validate before mutation")
        current = instance
        for key in path[:-1]:
            current = current[key]
        if delete:
            del current[path[-1]]
        else:
            current[path[-1]] = value
        self.assertTrue(self.errors(target, instance), f"Invalid mutation accepted: {path}")

    def test_all_mapped_examples_and_negatives(self):
        mapping = self.read("examples/schema-map.json")
        for path, spec in mapping.items():
            with self.subTest(path=path):
                target = spec["schema"].removeprefix("schemas/")
                self.assertEqual(not bool(self.errors(target, self.read(path))), spec.get("valid", True))

    def test_missing_organization_scope(self):
        self.reject_change("platform/foundation.schema.json#/$defs/Organization", "examples/platform/Organization.json", ["organizationId"], delete=True)

    def test_missing_workspace_scope(self):
        self.reject_change("platform/foundation.schema.json#/$defs/ResourceOwnership", "examples/platform/ResourceOwnership.json", ["workspaceId"], delete=True)

    def test_invalid_tenant_context(self):
        self.reject_change("platform/foundation.schema.json#/$defs/TenantContext", "examples/platform/TenantContext.json", ["authorizationContextReference"], delete=True)

    def test_invalid_principal_type(self):
        self.reject_change("platform/foundation.schema.json#/$defs/Principal", "examples/platform/Principal.json", ["principalType"], "god-mode")

    def test_invalid_role_assignment(self):
        self.reject_change("platform/foundation.schema.json#/$defs/RoleAssignment", "examples/platform/RoleAssignment.json", ["scope", "organizationId"], delete=True)

    def test_invalid_policy_expression(self):
        self.assertTrue(self.errors("policies/expression.schema.json", {"op": "exec", "script": "forbidden"}))

    def test_typed_literal_no_boolean_string_coercion(self):
        value = {"op": "eq", "left": {"kind": "literal", "valueType": "boolean", "value": "true"}, "right": {"kind": "literal", "valueType": "boolean", "value": True}}
        self.assertTrue(self.errors("policies/expression.schema.json", value))

    def test_unsupported_mandatory_obligation(self):
        self.reject_change("policies/decision.schema.json#/$defs/Obligation", "examples/policies/obligation.json", ["type"], "arbitrary-shell")

    def test_missing_enforcement_points(self):
        self.reject_change("policies/decision.schema.json#/$defs/Obligation", "examples/policies/obligation.json", ["enforcementPoints"], [])

    def test_invalid_secret_reference(self):
        self.reject_change("platform/foundation.schema.json#/$defs/SecretReference", "examples/platform/SecretReference.json", ["providerId"], delete=True)

    def test_plaintext_credentials_rejected(self):
        self.reject_change("resources/connector-configuration.schema.json", "examples/resources/connector-configuration.example.json", ["spec", "password"], "synthetic-canary")

    def test_invalid_audit_event(self):
        self.reject_change("platform/foundation.schema.json#/$defs/AuditEvent", "examples/platform/AuditEvent.json", ["redactedMetadata", "secret"], "synthetic-canary")

    def test_invalid_metric_expression(self):
        self.assertTrue(self.errors("semantic/metric-expression.schema.json", {"node": "function_call", "function": "eval", "args": []}))

    def test_invalid_sql_request(self):
        self.reject_change("query/governed-query.schema.json#/$defs/DirectSQLRequest", "examples/queries/direct-sql.json", ["requestedLimits", "maxRows"], -1)

    def test_sql_schema_does_not_claim_sql_safety(self):
        value = self.read("examples/queries/direct-sql.json")
        value["sql"] = "DELETE FROM synthetic_table"
        self.assertFalse(self.errors("query/governed-query.schema.json#/$defs/DirectSQLRequest", value), "AST/runtime safety is deliberately a separate gate, never keyword schema filtering")

    def test_cancelled_result_cannot_expose_rows(self):
        self.reject_change("results/result-envelope.schema.json", "examples/resources/result-envelope.example.json", ["status"], "cancelled")

    def test_stale_result_requires_warning(self):
        self.reject_change("results/result-envelope.schema.json", "examples/resources/result-envelope.example.json", ["quality", "freshness"], "stale")

    def test_pagination_must_match_cursor(self):
        self.reject_change("platform/foundation.schema.json#/$defs/Pagination", "examples/platform/Pagination.json", ["hasMore"], True)

    def test_platform_scope_explicit_not_missing_org(self):
        self.reject_change("platform/foundation.schema.json#/$defs/ResourceOwnership", "examples/platform/ResourceOwnership.json", ["organizationId"], delete=True)

    def test_allow_decision_requires_expiration(self):
        self.reject_change("policies/decision.schema.json#/$defs/Response", "examples/policies/decision-response.json", ["expiresAt"], delete=True)

    def test_all_non_allow_outcomes_structurally_distinct(self):
        value = self.read("examples/policies/decision-response.json")
        for effect in ("deny", "not-applicable", "indeterminate", "evaluation-failure"):
            with self.subTest(effect=effect):
                item = deepcopy(value)
                item["effect"] = effect
                self.assertFalse(self.errors("policies/decision.schema.json#/$defs/Response", item))

    def test_validation_issue_coverage_preserves_nineteen_ids(self):
        issues = self.read("docs/13-development/validation-coverage.json")["issues"]
        self.assertEqual([x["id"] for x in issues], [f"VAL-{n:03}" for n in range(1,20)])
        self.assertTrue(all(x["status"] != "Resolved" for x in issues))

    def test_strict_success_cannot_claim_partial_completeness(self):
        self.reject_change("results/result-envelope.schema.json", "examples/resources/result-envelope.example.json", ["quality", "completeness"], "partial")

    def test_unknown_audit_event_type(self):
        self.reject_change("platform/foundation.schema.json#/$defs/AuditEvent", "examples/platform/AuditEvent.json", ["eventType"], "arbitrary-event")

    def test_schema_identifiers_are_unique(self):
        ids = [json.loads(p.read_text(encoding="utf-8"))["$id"] for p in (ROOT / "schemas").rglob("*.schema.json")]
        self.assertEqual(len(ids), len(set(ids)))

    def test_json_duplicate_keys_rejected(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("hardening_checks", ROOT / "scripts/validate_hardening.py")
        checks = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checks)
        with self.assertRaises(ValueError):
            json.loads('{"effect":"deny","effect":"allow"}', object_pairs_hook=checks.unique_json_pairs)

    def test_yaml_duplicate_keys_rejected(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("hardening_checks", ROOT / "scripts/validate_hardening.py")
        checks = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checks)
        with self.assertRaises(ValueError):
            checks.load_yaml_strict("effect: deny\neffect: allow\n")

    def test_platform_context_not_accidental_missing_tenant(self):
        self.reject_change("platform/foundation.schema.json#/$defs/PlatformContext", "examples/platform/PlatformContext.json", ["scopeType"], delete=True)

    def test_unresolved_actor_only_for_authentication_failure(self):
        self.reject_change("platform/foundation.schema.json#/$defs/AuditEvent", "examples/platform/AuditEvent-unresolved.json", ["eventType"], "query-execution")

    def test_tenant_policy_request_requires_membership(self):
        self.reject_change("policies/decision.schema.json#/$defs/Request", "examples/policies/decision-request.json", ["subject", "organizationMembership"], delete=True)

    def test_reference_document_cached_for_repeated_pointers(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("hardening_checks", ROOT / "scripts/validate_hardening.py")
        checks = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checks)
        checks.read_document.cache_clear()
        source = ROOT / "schemas/platform/foundation.schema.json"
        checks.resolve_pointer(ROOT, source, "#/$defs/Principal")
        checks.resolve_pointer(ROOT, source, "#/$defs/Organization")
        self.assertEqual(checks.read_document.cache_info().misses, 1)
        self.assertEqual(checks.read_document.cache_info().hits, 1)

    def test_failed_result_requires_sanitized_error(self):
        value = self.read("examples/resources/result-envelope.example.json")
        value.update(status="failed", data=[])
        self.assertTrue(self.errors("results/result-envelope.schema.json", value))

    def test_historical_evidence_remains_initial_counts(self):
        value = self.read("docs/validation-results.json")
        self.assertEqual(value["counts"]["schemas"], 15)
        self.assertEqual(value["counts"]["positiveExamplesValidated"], 20)


if __name__ == "__main__":
    unittest.main()
