"""Additional structural checks; never evaluates production authorization."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
import re


@lru_cache(maxsize=256)
def read_document(file: Path):
    # OpenAPI contains many local references. Parse each target once rather than
    # repeatedly reparsing the complete entry document for every pointer.
    if file.suffix in {".yaml", ".yml"}:
        return load_yaml_strict(file.read_text(encoding="utf-8"))
    return json.loads(file.read_text(encoding="utf-8"), object_pairs_hook=unique_json_pairs)


def resolve_pointer(root: Path, source: Path, target: str):
    path, _, pointer = target.partition("#")
    if ":" in path:
        raise ValueError(f"Network reference prohibited: {target}")
    file = (source.parent / path).resolve() if path else source
    if not file.is_relative_to(root):
        raise ValueError(f"Reference escapes repository: {target}")
    value = read_document(file)
    for key in pointer.lstrip("/").split("/") if pointer else []:
        value = value[key.replace("~1", "/").replace("~0", "~")]
    return value, file


def unique_json_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON property: {key}")
        result[key] = value
    return result


def historical_duplicate_allowlist(root: Path):
    """Archived historical JSON may repeat only declared, value-identical keys."""
    contract_path = root / "docs/historical-archive-integrity.json"
    if not contract_path.is_file():
        return {}
    try:
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
        return {
            item["path"]: set(item.get("duplicateProperties", []))
            for item in contract.get("historicalManifests", [])
            if isinstance(item, dict) and isinstance(item.get("path"), str)
        }
    except (ValueError, UnicodeError, TypeError):
        return {}


def parse_historical_json(text: str, allowed_duplicates: set[str]):
    def hook(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                if key not in allowed_duplicates:
                    raise ValueError(f"Undeclared duplicate JSON property: {key}")
                if result[key] != value or type(result[key]) is not type(value):
                    raise ValueError(f"Conflicting duplicate JSON property: {key}")
            else:
                result[key] = value
        return result
    return json.loads(text, object_pairs_hook=hook)


def load_yaml_strict(text):
    import yaml

    class UniqueLoader(yaml.SafeLoader):
        pass

    def mapping(loader, node):
        loader.flatten_mapping(node)
        return unique_json_pairs(loader.construct_pairs(node, deep=True))

    UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)
    return yaml.load(text, Loader=UniqueLoader)


def validate_hardening(root: Path, error, warnings, counts, require_openapi=False):
    read_document.cache_clear()
    try:
        import yaml
        from openapi_spec_validator import validate
    except ImportError:
        message = "PyYAML/openapi-spec-validator missing; OpenAPI/YAML validation unavailable"
        (error if require_openapi else warnings.append)(message)
        return
    yaml_files = [p for p in root.rglob("*") if p.suffix in {".yaml", ".yml"} and p.relative_to(root).parts[0] not in {".git", ".venv", ".venv-validation", "node_modules"}]
    json_files = [p for p in root.rglob("*.json") if p.relative_to(root).parts[0] not in {".git", "resources", ".venv", ".venv-validation", "node_modules"}]
    historical_duplicates = historical_duplicate_allowlist(root)
    for file in json_files:
        relative = file.relative_to(root).as_posix()
        try:
            text = file.read_text(encoding="utf-8")
            if relative in historical_duplicates:
                parse_historical_json(text, historical_duplicates[relative])
            else:
                json.loads(text, object_pairs_hook=unique_json_pairs)
        except (ValueError, UnicodeError) as exc:
            error(f"Invalid JSON: {file.relative_to(root)}: {exc}")
    counts["jsonFilesParsed"] = len(json_files)
    operations = 0
    api_examples = 0
    for file in yaml_files:
        try:
            value = load_yaml_strict(file.read_text(encoding="utf-8"))
            if not isinstance(value, dict) or "openapi" not in value:
                continue
            # Validate original document with local-file base; reference handlers are
            # checked first and remote URIs are forbidden by this structural pass.
            def walk(node):
                if isinstance(node, dict):
                    for key, child in node.items():
                        if key == "$ref":
                            resolve_pointer(root, file, child)
                        else:
                            walk(child)
                elif isinstance(node, list):
                    for child in node: walk(child)
            walk(value)
            validate(value, base_uri=file.as_uri())
            from jsonschema import Draft202012Validator, FormatChecker
            from referencing import Registry, Resource
            documents = [(p, json.loads(p.read_text(encoding="utf-8"))) for p in (root / "schemas").rglob("*.schema.json")]
            resources = []
            for schema_file, document in documents:
                resource = Resource.from_contents(document)
                resources.extend([(document["$id"], resource), (schema_file.as_uri(), resource)])
            api_resource = Resource.from_contents({"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": file.as_uri(), **value})
            registry = Registry().with_resources(resources + [(file.as_uri(), api_resource)])
            opids = []
            for path, methods in value["paths"].items():
                for method, operation in methods.items():
                    if method not in {"get", "post", "patch", "put", "delete"}: continue
                    opids.append(operation["operationId"])
                    for required in ["summary", "description", "security", "responses", "x-authorization", "x-tenant-scope", "x-audit", "x-validation"]:
                        if required not in operation: error(f"Missing {required} in {operation['operationId']}")
                    if method in {"post", "patch", "put"} and "requestBody" not in operation:
                        error(f"Missing request schema in {operation['operationId']}")
                    if not any(code in operation["responses"] for code in ("200", "201", "202", "204")):
                        error(f"Missing success response in {operation['operationId']}")
                    containers = []
                    escaped = path.replace("~", "~0").replace("/", "~1")
                    if "requestBody" in operation:
                        containers.append((operation["requestBody"], f"#/paths/{escaped}/{method}/requestBody"))
                    containers += [(response, f"#/paths/{escaped}/{method}/responses/{status}") for status, response in operation["responses"].items()]
                    for container, pointer in containers:
                        for media_type, media in container.get("content", {}).items():
                            if "example" not in media:
                                error(f"Missing OpenAPI example in {operation['operationId']} {pointer}")
                                continue
                            encoded = media_type.replace("~", "~0").replace("/", "~1")
                            target = file.as_uri() + pointer + f"/content/{encoded}/schema"
                            validator = Draft202012Validator({"$ref": target}, registry=registry, format_checker=FormatChecker())
                            failures = list(validator.iter_errors(media["example"]))
                            if failures:
                                error(f"Invalid OpenAPI example {operation['operationId']}: {failures[0].message}")
                            else:
                                api_examples += 1
            if len(opids) != len(set(opids)): error("Duplicate OpenAPI operationId")
            operations += len(opids)
        except Exception as exc:
            error(f"YAML/OpenAPI {file.relative_to(root)}: {type(exc).__name__}: {exc}")
    counts.update(yamlFiles=len(yaml_files), openapiOperations=operations, openapiExamplesValidated=api_examples)
    foundation = json.loads((root / "schemas/platform/foundation.schema.json").read_text(encoding="utf-8"))["$defs"]
    required_definitions = {"Organization", "OrganizationSettings", "OrganizationMembership", "Workspace", "WorkspaceMembership", "Principal", "ServiceAccount", "Role", "Permission", "RoleAssignment", "TenantContext", "PlatformContext", "ResourceOwnership", "PlatformResourceOwnership", "ResourceReference", "SecretReference", "AuditEvent", "Error", "Pagination", "ConcurrencyVersion"}
    if not required_definitions.issubset(foundation):
        error(f"Missing required Phase 1 definitions: {sorted(required_definitions - foundation.keys())}")
    decision = json.loads((root / "schemas/policies/decision.schema.json").read_text(encoding="utf-8"))["$defs"]
    if not {"Request", "Response", "Obligation"}.issubset(decision):
        error("Missing required policy decision contracts")
    coverage = json.loads((root / "docs/13-development/validation-coverage.json").read_text(encoding="utf-8"))
    ids = [item["id"] for item in coverage["issues"]]
    if len(ids) != len(set(ids)) or not set(f"VAL-{n:03}" for n in range(1,20)).issubset(ids):
        error("VAL-001..019 coverage must be unique and complete")
    for item in coverage["issues"]:
        for field in ["owner", "originalDescription", "originalEvidence", "originalGate", "adrs", "contexts", "specifications", "relatedContracts", "status", "decision", "requiredTests", "availableEvidence", "missingEvidence", "dependencies", "readinessGate", "blocking", "resolutionCriteria", "remainingActions", "severity", "phase", "category"]:
            if field not in item or item[field] in (None, "", []): error(f"Missing {field} for {item['id']}")
        if item["status"] == "Resolved" and item["missingEvidence"]:
            error(f"Issue closed with missing evidence: {item['id']}")
        for path in item["specifications"]:
            if not (root/path).is_file():error(f"Missing validation specification: {path}")
    counts["validationIssuesCovered"] = len(ids)
    priorities = json.loads((root / "docs/12-mvp/priority-baseline.json").read_text(encoding="utf-8"))
    expected = {"bi-integration":"P1","configuration-import-export":"P1","dashboard-builder":"P1","scheduled-analytics":"P1","basic-forecasting":"P1","advanced-analytics":"P2","managed-materialization":"P1","intelligent-suggestions":"P1","lineage-visualization":"P1","extension-marketplace":"P2","distributed-data-planes":"P2"}
    if priorities["priorities"] != expected:error("MVP priority baseline changed without explicit review")
    scope = (root / "docs/12-mvp/mvp-scope.md").read_text(encoding="utf-8").split("## P1 enhancements", 1)[1].split("## P2 target", 1)[0].lower()
    for phrase in ["bi connectors", "dashboard builder", "scheduled execution", "forecasting", "configuration import/export", "lineage visualization", "intelligent semantic suggestions", "materialization"]:
        if phrase not in scope:
            error(f"Authoritative P1 scope missing preserved priority: {phrase}")
    counts["priorityAssertions"] = len(expected)
    backlog = (root / "docs/13-development/phase-01-backlog.md").read_text(encoding="utf-8")
    tasks = list(re.finditer(r"^## (P1-\d{3}) — .+$", backlog, re.M))
    ids = [task.group(1) for task in tasks]
    if len(ids) != len(set(ids)) or not {f"P1-{n:03}" for n in range(1, 19)}.issubset(ids):
        error("Phase 1 backlog must preserve unique original task identifiers")
    seen = set()
    for n, task in enumerate(tasks):
        block = backlog[task.end():tasks[n + 1].start() if n + 1 < len(tasks) else len(backlog)]
        declaration = re.search(r"\*\*Dependencies:\*\* ([^.]+)\.", block)
        if declaration is None:
            error(f"Missing explicit dependency declaration: {task.group(1)}")
        else:
            for dependency in re.findall(r"P1-\d{3}", declaration.group(1)):
                if dependency not in seen:
                    error(f"Missing, cyclic or out-of-order task dependency: {task.group(1)} -> {dependency}")
        seen.add(task.group(1))
    counts["phaseOneBacklogTasksValidated"] = len(tasks)
