"""Validate the engineering foundation, not production behavior.

No network, infrastructure or Git side effects. Writes current evidence separately
from the immutable initialization report. Phase 0.1 extends, never replaces, checks.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
from importlib.metadata import version
import json
from pathlib import Path
import platform
import re
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
ERRORS: list[str] = []
WARNINGS: list[str] = []
COUNTS: dict[str, int] = {}
VERSIONS: dict[str, str] = {}


def security_shape_mutations(schema_name: str, instance: dict) -> list[dict]:
    """Negative shape cases only; none proves runtime authorization or safety."""
    mutations = []

    def set_field(path: list, value) -> None:
        altered = deepcopy(instance)
        target = altered
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value
        mutations.append(altered)

    if schema_name == "connector-configuration.schema.json":
        set_field(["spec", "readOnly"], False)
        set_field(["spec", "tlsRequired"], False)
        set_field(["spec", "password"], "synthetic-canary-do-not-export")
        set_field(["spec", "port"], 0)
    elif schema_name == "pipeline.schema.json":
        set_field(["spec", "nodes", 0, "type"], "ShellExecute")
        set_field(["spec", "nodes", 0, "config"], {"url": "https://example.invalid"})
    elif schema_name == "analytical-tool.schema.json":
        set_field(["spec", "toolType"], "arbitrary-http")
        set_field(["spec", "limits", "timeoutSeconds"], 0)
    elif schema_name == "mcp-endpoint.schema.json":
        set_field(["spec", "consumerIdentityRequired"], False)
        set_field(["spec", "auditRequired"], False)
        set_field(["spec", "path"], "/admin")
    elif schema_name == "resource-package.schema.json":
        set_field(["spec", "containsBusinessData"], True)
        set_field(["spec", "resources", 0, "path"], "../outside.json")
    elif schema_name == "extension-manifest.schema.json":
        set_field(["spec", "capabilities"], ["shell.execute"])
        set_field(["spec", "integrity", "sha256"], "not-a-digest")
    elif schema_name == "result-envelope.schema.json":
        if not instance.get("warnings"):
            set_field(["status"], "partial")  # empty warnings cannot accompany partial status
    elif schema_name == "semantic-query.schema.json":
        set_field(["limit"], 0)
        set_field(["qualityPolicy"], "silently-stale")
    elif schema_name == "assistant.schema.json":
        set_field(["spec", "conversationRetentionDays"], -1)
        set_field(["spec", "apiKey"], "synthetic-canary-do-not-export")
    return mutations


def error(message: str) -> None:
    ERRORS.append(message)


def slugify(heading: str) -> str:
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def validate_links(files: list[Path]) -> None:
    count = 0
    for file in files:
        text = file.read_text(encoding="utf-8")
        for match in re.finditer(r"\[[^\]\n]+\]\(([^)]+)\)", text):
            target = match.group(1).split(' "')[0]
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target):
                continue
            path, _, fragment = unquote(target).partition("#")
            resolved = (file.parent / path).resolve() if path else file
            if not resolved.is_relative_to(ROOT):
                error(f"Escaping link: {file.relative_to(ROOT)} -> {target}")
            elif not resolved.exists():
                error(f"Broken link: {file.relative_to(ROOT)} -> {target}")
            elif fragment and resolved.suffix == ".md":
                target_text = resolved.read_text(encoding="utf-8")
                headings = re.findall(r"^#+\s+(.+)$", target_text, re.M)
                line_ref = re.fullmatch(r"L([1-9][0-9]{0,8})", fragment)
                valid_line = line_ref is not None and int(line_ref[1]) <= len(
                    target_text.splitlines()
                )
                if not valid_line and fragment not in {slugify(h) for h in headings}:
                    error(f"Missing fragment: {file.relative_to(ROOT)} -> {target}")
            count += 1
    COUNTS["relativeMarkdownLinks"] = count


def validate_documents() -> None:
    manifest = json.loads((ROOT / "docs/foundation-manifest.json").read_text(encoding="utf-8"))
    for path in manifest["generatedPaths"] + manifest["documentationPaths"] + manifest.get("supplementalPaths", []) + manifest.get("hardeningPaths", []):
        if path == "docs/validation-results.json":
            continue
        file = ROOT / path
        if not file.exists():
            error(f"Missing required artifact: {path}")
    md = [p for p in ROOT.rglob("*.md") if p.relative_to(ROOT).parts[0] not in {".git", "resources", ".venv", ".venv-validation", "node_modules", ".tools"}]
    validate_links(md)
    for path in manifest["documentationPaths"]:
        file = ROOT / path
        if file.exists() and len(file.read_text(encoding="utf-8").split()) < 90:
            error(f"Insufficient substantive documentation: {path}")
    adrs = sorted((ROOT / "docs/adr").glob("ADR-*.md"))
    numbers = [int(p.name[4:7]) for p in adrs]
    if numbers != list(range(1, 61)):
        error("ADR coverage must preserve 001..059 plus proposed coordination ADR-060")
    adr_names = {p.name for p in adrs}
    required = ["Context", "Problem statement", "Decision", "Considered alternatives", "Decision rationale", "Positive consequences", "Negative consequences", "Implementation constraints", "Security implications", "MVP impact", "Related ADRs", "Related technical specifications", "Open issues"]
    for file in adrs:
        text = file.read_text(encoding="utf-8")
        for heading in required:
            if "## " + heading not in text:
                error(f"Missing ADR section {heading}: {file.name}")
        expected = "Proposed" if int(file.name[4:7]) in {37, 38, 41, 45} else "Accepted"
        if f"**Status:** {expected}" not in text:
            error(f"Unexpected ADR status: {file.name}")
    definitions: Counter[str] = Counter()
    for file in md:
        text = file.read_text(encoding="utf-8")
        definitions.update(re.findall(r"\*\*((?:FR|NFR|SEC|GOV|DEP|AC)-[A-Z0-9-]+-\d{3}|(?:GOV|DEP)-\d{3}):?\*\*", text))
        for ref in re.findall(r"ADR-\d{3}-[a-z0-9-]+\.md", text):
            if ref not in adr_names:
                error(f"Missing ADR target {ref}: {file.relative_to(ROOT)}")
    for identifier, count in definitions.items():
        if count > 1:
            error(f"Duplicate requirement/acceptance definition: {identifier} ({count})")
    for file in md:
        for identifier in re.findall(r"\b(?:FR|NFR|SEC|AC)-[A-Z][A-Z0-9-]*-\d{3}\b", file.read_text(encoding="utf-8")):
            if identifier not in definitions:
                error(f"Undefined requirement reference: {identifier} in {file.relative_to(ROOT)}")
    for file in (ROOT / "docs/05-subsystems").glob("*.md"):
        text = file.read_text(encoding="utf-8")
        sections = [int(n) for n in re.findall(r"^## (\d+)\.", text, re.M)]
        if sections != list(range(1, 26)):
            error(f"Subsystem must have all 25 sections: {file.name}")
    COUNTS.update(markdownFiles=len(md), adrs=len(adrs), requirementAndAcceptanceDefinitions=len(definitions), requiredDocumentationPages=len(manifest["documentationPaths"]))
    index = (ROOT / "docs/adr/index.md").read_text(encoding="utf-8")
    indexed_ids = [int(value) for value in re.findall(r"^\| \[ADR-(\d{3})\]", index, re.M)]
    if indexed_ids != list(range(1, 61)):
        error("ADR index must preserve original identifiers and proposed ADR-060 exactly once in order")
    for file in adrs:
        text = file.read_text(encoding="utf-8")
        name = re.search(r"\*\*Title:\*\* (.+)", text).group(1)
        status = re.search(r"\*\*Status:\*\* (.+)", text).group(1)
        if f"| {name} | {status} |" not in index:
            error(f"ADR title/status index mismatch: {file.name}")


def walk_refs(value, file: Path) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "$ref":
                ref_path, _, fragment = child.partition("#")
                if ":" in ref_path:
                    error(f"External schema fetch prohibited: {file.name}: {child}")
                    continue
                target = (file.parent / ref_path).resolve() if ref_path else file
                if not target.is_file() or not target.is_relative_to(ROOT / "schemas"):
                    error(f"Invalid local schema reference: {file.name}: {child}")
                elif fragment:
                    current = json.loads(target.read_text(encoding="utf-8"))
                    try:
                        for item in fragment.lstrip("/").split("/"):
                            current = current[item.replace("~1", "/").replace("~0", "~")]
                    except (KeyError, TypeError):
                        error(f"Missing schema pointer: {file.name}: {child}")
            walk_refs(child, file)
    elif isinstance(value, list):
        for child in value:
            walk_refs(child, file)


def validate_schemas(require: bool) -> None:
    schemas = sorted((ROOT / "schemas").rglob("*.schema.json"))
    parsed = {p: json.loads(p.read_text(encoding="utf-8")) for p in schemas}
    for file, value in parsed.items():
        walk_refs(value, file)
        if value.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
            error(f"Wrong JSON Schema dialect: {file.name}")
    for file in (ROOT / "examples").rglob("*.json"):
        json.loads(file.read_text(encoding="utf-8"))
    COUNTS["schemas"] = len(schemas)
    inventory = json.loads((ROOT / "schemas/inventory.json").read_text(encoding="utf-8"))
    listed = [entry["path"] for entry in inventory["schemas"]]
    if set(listed) != {p.relative_to(ROOT).as_posix() for p in schemas} or len(listed) != len(set(listed)):
        error("Schema inventory must cover every schema exactly once, including all original fifteen")
    ids = [v["$id"] for v in parsed.values()]
    if len(ids) != len(set(ids)):
        error("Duplicate JSON Schema identifier")
    for entry in inventory["schemas"]:
        if entry["schemaId"] != parsed[ROOT / entry["path"]]["$id"]:
            error(f"Stale inventory schema identifier: {entry['path']}")
        if not (ROOT / entry["documentation"]).is_file():
            error(f"Missing inventory specification: {entry['documentation']}")
        for field in ("owner", "phase", "version", "relatedAdrs", "validationStatus"):
            if not entry.get(field):
                error(f"Missing schema inventory field {field}: {entry['path']}")
    mapping = json.loads((ROOT / "examples/schema-map.json").read_text(encoding="utf-8"))
    COUNTS["mappedExamples"] = len(mapping)
    try:
        from jsonschema import Draft202012Validator, FormatChecker
        from referencing import Registry, Resource
    except ImportError:
        message = "jsonschema not available: full schema meta-validation/example validation skipped"
        (error if require else WARNINGS.append)(message)
        return
    registry = Registry().with_resources((value["$id"], Resource.from_contents(value)) for value in parsed.values())
    for package in ("jsonschema", "referencing", "jsonschema-specifications", "attrs", "rpds-py", "typing-extensions", "PyYAML", "openapi-spec-validator"):
        try:
            VERSIONS[package] = version(package)
        except Exception:
            VERSIONS[package] = "not installed"
    for file, value in parsed.items():
        try:
            Draft202012Validator.check_schema(value)
        except Exception as exc:
            error(f"Invalid schema {file.name}: {exc}")
    positive = negative = 0
    for example_path, spec in mapping.items():
        schema_path, _, fragment = spec["schema"].partition("#")
        file = ROOT / schema_path
        document = parsed[file]
        value = {"$ref": document["$id"] + ("#" + fragment if fragment else "")}
        instance = json.loads((ROOT / example_path).read_text(encoding="utf-8"))
        validator = Draft202012Validator(value, registry=registry, format_checker=FormatChecker())
        errors = list(validator.iter_errors(instance))
        valid = spec.get("valid", True)
        if not valid:
            if not errors:
                error(f"Negative example unexpectedly accepted: {example_path}")
            else:
                negative += 1
            continue
        if errors:
            error(f"Invalid example {example_path}: {errors[0].message}")
        else:
            positive += 1
        # Reject unknown top-level fields and each missing required property.
        definition = document
        if fragment:
            for key in fragment.lstrip("/").split("/"):
                definition = definition[key]
        mutations = [{**instance, "unexpectedUnsafeField": "forbidden"}] if isinstance(instance, dict) else [None, True, {}, 0]
        mutations += [{k: v for k, v in instance.items() if k != required} for required in definition.get("required", [])]
        if not fragment:
            mutations += security_shape_mutations(file.name, instance)
        for mutation in mutations:
            if not list(validator.iter_errors(mutation)):
                error(f"Negative structural fixture unexpectedly accepted: {example_path}")
            else:
                negative += 1
    COUNTS.update(positiveExamplesValidated=positive, negativeStructuralMutationsRejected=negative)
    # Each schema/definition in the inventory has example coverage, not just file existence.
    contracts = [item["contract"] for item in inventory["contracts"]]
    if len(contracts) != len(set(contracts)):
        error("Duplicate contract identifier in inventory")
    mapped_contracts = {spec["schema"] for spec in mapping.values() if spec.get("valid", True)}
    if set(contracts) != mapped_contracts:
        error("Contract inventory must match all positive mapped schema/definition targets")
    for file in parsed:
        relative = file.relative_to(ROOT).as_posix()
        if not any(spec["schema"].partition("#")[0] == relative and spec.get("valid", True) for spec in mapping.values()):
            error(f"Missing positive example for schema file: {relative}")
    for contract in contracts:
        if not any(spec["schema"] == contract and spec.get("valid", True) for spec in mapping.values()):
            error(f"Missing positive example for contract: {contract}")
    COUNTS["inventoriedContracts"] = len(contracts)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-jsonschema", action="store_true")
    parser.add_argument("--require-openapi", action="store_true")
    parser.add_argument("--output", default="docs/hardening-validation-results.json")
    args = parser.parse_args()
    # Create the report target before link checks; replaced with actual results below.
    evidence = (ROOT / args.output).resolve()
    if evidence == ROOT / "docs/validation-results.json" or not evidence.is_relative_to(ROOT):
        parser.error("Preserve historical evidence; output must be a non-historical repository path")
    ERRORS.clear(); WARNINGS.clear(); COUNTS.clear(); VERSIONS.clear()
    if not evidence.exists():
        evidence.write_text("{}\n", encoding="utf-8")
    try:
        validate_documents()
        validate_schemas(args.require_jsonschema)
        from validate_hardening import validate_hardening
        validate_hardening(ROOT, error, WARNINGS, COUNTS, args.require_openapi)
    except Exception as exc:
        error(f"Validation interrupted: {type(exc).__name__}: {exc}")
    result = {
        "scope": "engineering foundation only; no production behavior tested",
        "command": "python scripts/validate_foundation.py" + (" --require-jsonschema" if args.require_jsonschema else "") + (" --require-openapi" if args.require_openapi else ""),
        "passed": not ERRORS,
        "counts": COUNTS,
        "validationDependencyVersions": VERSIONS,
        "validationEnvironment": {"python": platform.python_version(), "platform": sys.platform, "machine": platform.machine(), "dependencyScope": "isolated development-only venv; not production stack"},
        "errors": ERRORS,
        "warnings": WARNINGS,
        "notValidated": ["production functionality/security", "technology licensing", "dependency compatibility", "MCP/BI/SQL integration", "deployment/air-gap/recovery", "performance/SLO", "Mermaid rendering", "semantic authorization/referential integrity by JSON Schema"],
    }
    evidence.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
