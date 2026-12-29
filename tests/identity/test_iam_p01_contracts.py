"""Both JSON Schema and OpenAPI checks; Owner-executed only."""

import copy
import json
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname

from jsonschema import Draft202012Validator
from jsonschema_path import SchemaPath
from openapi_spec_validator import OpenAPIV31SpecValidator
from referencing import Registry, Resource
from referencing.exceptions import Unresolvable
import yaml


ROOT = Path(__file__).resolve().parents[2]


def _local_reference_document(uri):
    """Strict offline file-only handler for OpenAPI/JSON Schema references."""
    parsed = urlsplit(uri)
    if parsed.scheme != "file" or parsed.netloc not in {"", "localhost"}:
        raise ValueError("Only offline repository-local file references are allowed")
    path = Path(url2pathname(unquote(parsed.path))).resolve()
    if not path.is_relative_to(ROOT.resolve()) or path.suffix not in {".json", ".yaml", ".yml"}:
        raise ValueError("Reference escapes repository or has unsupported type")
    if not path.is_file():
        raise ValueError("Referenced local contract does not exist")
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        return json.loads(text)
    return yaml.safe_load(text)


def _validate_openapi(document, base_path):
    """Use supported OpenAPI 3.1 class API with deterministic local handlers."""
    handlers = {"file": _local_reference_document}
    schema_path = SchemaPath.from_dict(
        document, base_uri=base_path.resolve().as_uri(), handlers=handlers,
    )
    OpenAPIV31SpecValidator(schema_path).validate()


class P01Contracts(unittest.TestCase):
    def setUp(self):
        self.schema = json.loads((ROOT / "schemas/platform/iam-p01.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(self.schema)

    def validator(self, name):
        return Draft202012Validator({"$defs": self.schema["$defs"], "$ref": "#/$defs/" + name})

    def test_revision_and_secret_field_contracts(self):
        command = {"operationId": "op-test", "action": "membership.suspend",
                   "principalId": "person-a", "scope": {"type": "organization", "organizationId": "org-a"},
                   "expectedVersion": 1}
        self.validator("Command").validate(command)
        self.assertFalse(self.validator("Command").is_valid({k: v for k, v in command.items() if k != "expectedVersion"}))
        self.assertFalse(self.validator("Command").is_valid({**command, "password": "not-allowed-here"}))

    def test_receipt_rejects_secrets(self):
        value = {"operationId": "op-test", "action": "identity.create", "principalId": "person-a",
                 "scope": {"type": "platform"}, "version": 1, "outcome": "committed"}
        self.validator("Receipt").validate(value)
        self.assertFalse(self.validator("Receipt").is_valid({**value, "verifier": "not-a-verifier"}))

    def test_openapi_with_local_schema_references(self):
        path = ROOT / "packages/contracts/openapi/controlled-iam.yaml"
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        _validate_openapi(document, path)

    def test_missing_and_remote_local_references_are_rejected(self):
        path = ROOT / "packages/contracts/openapi/controlled-iam.yaml"
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        missing = copy.deepcopy(document)
        missing["paths"]["/api/v1/iam/users"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"] = \
            "../../../schemas/platform/missing-iam.schema.json#/$defs/Page"
        with self.assertRaises((ValueError, Unresolvable)):
            _validate_openapi(missing, path)
        remote = copy.deepcopy(document)
        remote["paths"]["/api/v1/iam/users"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"] = \
            "https://example.invalid/iam.schema.json#/$defs/Page"
        with self.assertRaises((ValueError, Unresolvable)):
            _validate_openapi(remote, path)
        missing_fragment = copy.deepcopy(document)
        missing_fragment["paths"]["/api/v1/iam/users"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"] = \
            "../../../schemas/platform/iam-p01.schema.json#/$defs/DoesNotExist"
        with self.assertRaises((ValueError, Unresolvable)):
            _validate_openapi(missing_fragment, path)

    def test_iam_schema_inventory_and_positive_examples_are_complete(self):
        inventory = json.loads((ROOT / "schemas/inventory.json").read_text(encoding="utf-8"))
        entries = [item for item in inventory["schemas"] if item["path"] == "schemas/platform/iam-p01.schema.json"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["schemaId"], self.schema["$id"])
        self.assertTrue((ROOT / entries[0]["documentation"]).is_file())
        mapping = json.loads((ROOT / "examples/schema-map.json").read_text(encoding="utf-8"))
        contracts = {item["contract"] for item in inventory["contracts"]}
        mapped_iam = [spec["schema"] for spec in mapping.values()
                      if spec["schema"].startswith("schemas/platform/iam-p01.schema.json")]
        self.assertGreaterEqual(len(mapped_iam), 3)
        self.assertTrue(set(mapped_iam).issubset(contracts))
        for example, spec in mapping.items():
            if not spec["schema"].startswith("schemas/platform/iam-p01.schema.json") or spec.get("valid", True) is not True:
                continue
            fragment = spec["schema"].partition("#")[2]
            name = fragment.rsplit("/", 1)[-1]
            self.validator(name).validate(
                json.loads((ROOT / example).read_text(encoding="utf-8"))
            )

    def test_openapi_operations_have_required_metadata_and_response_examples(self):
        path = ROOT / "packages/contracts/openapi/controlled-iam.yaml"
        schema_path = ROOT / "schemas/platform/iam-p01.schema.json"
        schema_resource = Resource.from_contents(self.schema)
        registry = Registry().with_resources([
            (self.schema["$id"], schema_resource),
            (schema_path.as_uri(), schema_resource),
        ])
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        required = ("summary", "description", "security", "x-authorization",
                    "x-tenant-scope", "x-audit", "x-validation")
        for route, methods in document["paths"].items():
            for method, operation in methods.items():
                if method not in {"get", "post"}:
                    continue
                with self.subTest(operation=operation["operationId"]):
                    for field in required:
                        self.assertIn(field, operation)
                        self.assertTrue(operation[field], field)
                    self.assertEqual(operation["security"], [{"ControlledSession": []}])
                    successful = [code for code in operation["responses"]
                                  if code in {"200", "201", "202", "204"}]
                    self.assertTrue(successful)
                    for code in successful:
                        media = operation["responses"][code]["content"]["application/json"]
                        self.assertIn("example", media)
                        schema = copy.deepcopy(media["schema"])
                        if "$ref" in schema:
                            ref_path, _, fragment = schema["$ref"].partition("#")
                            target = (path.parent / ref_path).resolve()
                            target_document = json.loads(target.read_text(encoding="utf-8"))
                            schema = {
                                "$id": path.as_uri(),
                                "$defs": target_document["$defs"],
                                "$ref": "#" + fragment,
                            }
                        else:
                            schema["$id"] = path.as_uri()
                        Draft202012Validator(schema, registry=registry).validate(
                            media["example"]
                        )
