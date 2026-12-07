"""Draft schemas, examples and contract documentation, not executable services."""
from __future__ import annotations

import json

from initialize_foundation import write
from build_foundation import put

BASE = "https://schemas.example.invalid/eaag/v1alpha1/"


def obj(properties: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties) if required is None else required, "additionalProperties": False}


def arr(items: dict, minimum: int = 0) -> dict:
    return {"type": "array", "items": items, "minItems": minimum}


STR = {"type": "string", "minLength": 1, "maxLength": 512}
ID = {"type": "string", "pattern": "^[a-z][a-z0-9._-]{0,127}$"}
POS = {"type": "integer", "minimum": 1}
NONNEG = {"type": "integer", "minimum": 0}
TIME = {"type": "string", "format": "date-time"}
REF = obj({"resourceId": ID, "revision": ID})
LIMITS = obj({"timeoutSeconds": POS, "maxRows": POS, "memoryMiB": POS})
JSON_SCHEMA = {"type": "object", "minProperties": 1, "description": "A JSON Schema object; recursively checked by application validation. Never execute embedded expressions."}
FIELD = obj({"name": ID, "type": {"enum": ["string", "integer", "number", "boolean", "date", "datetime"]}, "nullable": {"type": "boolean"}})
SCHEMAS: dict[str, dict] = {}
FIXTURES: dict[str, dict] = {}


def schema(path: str, definition: dict, example: dict) -> None:
    definition = {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": BASE + path, "title": path.split("/")[-1].replace(".schema.json", ""), "$comment": "Draft v1alpha1; unimplemented specification. Shape validation is not authorization.", **definition}
    SCHEMAS[path] = definition
    fixture_path = "examples/resources/" + path.split("/")[-1].replace(".schema.json", ".example.json")
    FIXTURES[fixture_path] = {"schema": "schemas/" + path, "value": example}
    write("schemas/" + path, json.dumps(definition, indent=2))
    write(fixture_path, json.dumps(example, indent=2))


def envelope(kind: str, spec: dict) -> dict:
    return obj({"apiVersion": {"const": "analytics.gateway/v1alpha1"}, "kind": {"const": kind}, "metadata": {"$ref": "../resources/resource.schema.json#/$defs/metadata"}, "spec": spec})


def sample(kind: str, spec: dict, name: str) -> dict:
    return {"apiVersion": "analytics.gateway/v1alpha1", "kind": kind, "metadata": {"id": name, "name": name, "organizationId": "org-synthetic", "workspaceId": "ws-synthetic", "ownerId": "user-synthetic"}, "spec": spec}


def contracts() -> None:
    metadata = obj({"id": ID, "name": STR, "organizationId": ID, "workspaceId": ID, "ownerId": ID, "labels": {"type": "object", "additionalProperties": {"type": "string", "maxLength": 256}}}, ["id", "name", "organizationId", "ownerId"])
    common = obj({"apiVersion": {"const": "analytics.gateway/v1alpha1"}, "kind": {"enum": ["Connection", "Dataset", "SemanticModel", "Metric", "Pipeline", "AnalyticalTool", "MCPEndpoint", "BIPublication", "Monitor", "Dashboard", "Policy", "Assistant", "Extension", "ResourcePack"]}, "metadata": {"$ref": "#/$defs/metadata"}, "spec": {"type": "object"}})
    common["$defs"] = {"metadata": metadata}
    common["description"] = "Common envelope only. Known kind-specific schemas must also validate the spec; unknown/unsupported specs cannot be imported based on this envelope alone."
    schema("resources/resource.schema.json", common, sample("Dataset", {"sourceRef": {"resourceId": "catalog-sales", "revision": "rev-1"}}, "dataset-sales"))

    physical = obj({"connectionRef": REF, "table": STR, "columns": arr(FIELD, 1)})
    logical = obj({"id": ID, "physicalTable": STR, "attributes": arr(ID, 1), "grain": arr(ID, 1)})
    relationship = obj({"fromEntity": ID, "fromAttribute": ID, "toEntity": ID, "toAttribute": ID, "cardinality": {"enum": ["one-to-one", "many-to-one", "one-to-many"]}})
    semantic = obj({"physical": arr(physical, 1), "logical": obj({"entities": arr(logical, 1), "relationships": arr(relationship)}), "business": obj({"concepts": arr(obj({"name": ID, "description": STR, "entityId": ID}))}), "dependencies": arr(REF)})
    sem = {"physical": [{"connectionRef": {"resourceId": "conn-sales", "revision": "rev-1"}, "table": "public.synthetic_sales", "columns": [{"name": "region", "type": "string", "nullable": False}, {"name": "amount", "type": "number", "nullable": False}]}], "logical": {"entities": [{"id": "sales", "physicalTable": "public.synthetic_sales", "attributes": ["region", "amount"], "grain": ["region"]}], "relationships": []}, "business": {"concepts": [{"name": "sales", "description": "Synthetic regional sales totals", "entityId": "sales"}]}, "dependencies": []}
    schema("semantic/semantic-model.schema.json", envelope("SemanticModel", semantic), sample("SemanticModel", sem, "model-sales"))
    metric_spec = obj({"semanticModelRef": REF, "entity": ID, "aggregation": {"enum": ["sum", "count", "avg", "min", "max"]}, "attribute": ID, "dimensions": arr(ID), "unit": STR})
    schema("semantic/metric.schema.json", envelope("Metric", metric_spec), sample("Metric", {"semanticModelRef": {"resourceId": "model-sales", "revision": "rev-1"}, "entity": "sales", "aggregation": "sum", "attribute": "amount", "dimensions": ["region"], "unit": "synthetic-currency"}, "metric-revenue"))
    scalar = {"type": ["string", "number", "boolean", "null"]}
    filter_type = obj({"attribute": ID, "operator": {"enum": ["eq", "ne", "lt", "lte", "gt", "gte"]}, "value": scalar})
    query = obj({"semanticModelRef": REF, "metrics": arr(REF, 1), "dimensions": arr(ID), "filters": arr(filter_type), "sort": arr(obj({"field": ID, "direction": {"enum": ["asc", "desc"]}})), "limit": {"type": "integer", "minimum": 1, "maximum": 100000}, "qualityPolicy": {"enum": ["strict", "best-effort", "authorized-previous"]}}, ["semanticModelRef", "metrics", "dimensions", "filters", "limit", "qualityPolicy"])
    query_example = {"semanticModelRef": {"resourceId": "model-sales", "revision": "rev-1"}, "metrics": [{"resourceId": "metric-revenue", "revision": "rev-1"}], "dimensions": ["region"], "filters": [], "limit": 100, "qualityPolicy": "strict"}
    schema("query/semantic-query.schema.json", query, query_example)

    # Typed per-node configurations deliberately exclude code, URLs and arbitrary expressions.
    node_configs = {
        "DatasetInput": obj({"datasetRef": REF}), "SemanticQuery": obj({"query": query}), "MetricInput": obj({"metricRef": REF}),
        "Filter": obj({"filters": arr(filter_type, 1)}), "SelectColumns": obj({"columns": arr(ID, 1)}),
        "Join": obj({"joinType": {"enum": ["inner", "left"]}, "leftKey": ID, "rightKey": ID}),
        "Aggregate": obj({"groupBy": arr(ID), "attribute": ID, "operation": {"enum": ["sum", "count", "avg", "min", "max"]}, "as": ID}),
        "Sort": obj({"field": ID, "direction": {"enum": ["asc", "desc"]}}),
        "Calculate": obj({"left": ID, "operator": {"enum": ["add", "subtract", "multiply", "divide"]}, "right": ID, "as": ID}),
        "Chart": obj({"chartType": {"enum": ["bar", "line", "scatter"]}, "x": ID, "y": ID}), "StructuredOutput": obj({"columns": arr(ID, 1)}),
    }
    node_variants = [obj({"id": ID, "type": {"const": kind}, "config": config}) for kind, config in node_configs.items()]
    edge = obj({"fromNode": ID, "fromPort": ID, "toNode": ID, "toPort": ID})
    pipeline_spec = obj({"nodes": arr({"oneOf": node_variants}, 1), "edges": arr(edge), "parameters": JSON_SCHEMA, "limits": LIMITS})
    pipe = {"nodes": [{"id": "input", "type": "SemanticQuery", "config": {"query": query_example}}, {"id": "output", "type": "StructuredOutput", "config": {"columns": ["region", "revenue"]}}], "edges": [{"fromNode": "input", "fromPort": "dataset", "toNode": "output", "toPort": "dataset"}], "parameters": {"type": "object", "properties": {}, "additionalProperties": False}, "limits": {"timeoutSeconds": 30, "maxRows": 100, "memoryMiB": 256}}
    schema("pipeline/pipeline.schema.json", envelope("Pipeline", pipeline_spec), sample("Pipeline", pipe, "pipeline-sales"))
    tool_spec = obj({"displayName": STR, "description": STR, "toolType": {"enum": ["generic", "semantic", "metric", "saved-query", "pipeline", "approved-algorithm", "approved-plugin"]}, "sourceRef": REF, "inputSchema": JSON_SCHEMA, "outputSchema": JSON_SCHEMA, "requiredPermissions": arr(ID, 1), "limits": LIMITS, "dataExposurePolicy": obj({"policyRef": REF, "allowedChannels": arr({"enum": ["rest", "mcp", "assistant", "bi"]}, 1)})})
    tool = {"displayName": "Synthetic regional revenue", "description": "Returns governed regional revenue totals", "toolType": "pipeline", "sourceRef": {"resourceId": "pipeline-sales", "revision": "rev-1"}, "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}, "outputSchema": {"type": "object", "required": ["resultId"], "properties": {"resultId": {"type": "string"}}, "additionalProperties": False}, "requiredPermissions": ["analytics.execute"], "limits": {"timeoutSeconds": 30, "maxRows": 100, "memoryMiB": 256}, "dataExposurePolicy": {"policyRef": {"resourceId": "policy-sales", "revision": "rev-1"}, "allowedChannels": ["rest", "mcp"]}}
    schema("tools/analytical-tool.schema.json", envelope("AnalyticalTool", tool_spec), sample("AnalyticalTool", tool, "tool-revenue"))
    endpoint = obj({"path": {"type": "string", "pattern": "^/mcp/[a-z][a-z0-9-]*$"}, "tools": arr(REF, 1), "consumerIdentityRequired": {"const": True}, "allowedConsumerIds": arr(ID, 1), "allowedModels": arr(STR), "rateLimitPerMinute": POS, "maxResultRows": POS, "policyRef": REF, "auditRequired": {"const": True}})
    schema("tools/mcp-endpoint.schema.json", envelope("MCPEndpoint", endpoint), sample("MCPEndpoint", {"path": "/mcp/finance", "tools": [{"resourceId": "tool-revenue", "revision": "rev-1"}], "consumerIdentityRequired": True, "allowedConsumerIds": ["service-synthetic"], "allowedModels": [], "rateLimitPerMinute": 30, "maxResultRows": 100, "policyRef": {"resourceId": "policy-sales", "revision": "rev-1"}, "auditRequired": True}, "endpoint-finance"))
    policy_spec = obj({"effect": {"enum": ["permit", "deny"]}, "subjects": arr(ID, 1), "actions": arr(ID, 1), "resources": arr(ID, 1), "conditions": arr(obj({"attribute": ID, "operator": {"enum": ["eq", "ne"]}, "value": scalar})), "obligations": arr(obj({"type": {"enum": ["max-rows", "mask-column", "locality", "deny-export"]}, "value": scalar}))})
    schema("policies/policy.schema.json", envelope("Policy", policy_spec), sample("Policy", {"effect": "permit", "subjects": ["group-analysts"], "actions": ["analytics.execute"], "resources": ["tool-revenue"], "conditions": [], "obligations": [{"type": "max-rows", "value": 100}]}, "policy-sales"))
    job = obj({"jobId": ID, "organizationId": ID, "workspaceId": ID, "subjectId": ID, "targetRef": REF, "input": {"type": "object", "description": "Must additionally validate against the target revision's input schema; never include credential material."}, "state": {"enum": ["accepted", "queued", "running", "succeeded", "failed", "cancelled"]}, "attempt": NONNEG, "idempotencyKey": STR, "policyDecisionId": ID, "limits": LIMITS, "createdAt": TIME, "deadlineAt": TIME, "correlationId": ID})
    schema("query/execution-job.schema.json", job, {"jobId": "job-synthetic", "organizationId": "org-synthetic", "workspaceId": "ws-synthetic", "subjectId": "user-synthetic", "targetRef": {"resourceId": "pipeline-sales", "revision": "rev-1"}, "input": {}, "state": "accepted", "attempt": 0, "idempotencyKey": "request-synthetic-1", "policyDecisionId": "decision-1", "limits": {"timeoutSeconds": 30, "maxRows": 100, "memoryMiB": 256}, "createdAt": "2026-01-01T00:00:00Z", "deadlineAt": "2026-01-01T00:00:30Z", "correlationId": "corr-1"})
    output_schema = obj({"fields": arr(FIELD)})
    provenance = obj({"sources": arr(ID), "semanticRevisions": arr(REF), "metricRevisions": arr(REF), "pipelineRevisions": arr(REF), "algorithmVersions": arr(STR)})
    quality = obj({"policy": {"enum": ["strict", "best-effort", "authorized-previous"]}, "completeness": {"enum": ["complete", "partial", "unknown"]}, "freshness": {"enum": ["current", "stale", "unknown"]}, "evaluations": arr(STR), "uncertainty": obj({"method": STR, "confidenceLevel": {"type": "number", "exclusiveMinimum": 0, "exclusiveMaximum": 1}, "lower": {"type": "number"}, "upper": {"type": "number"}}, ["method"])}, ["policy", "completeness", "freshness", "evaluations"])
    result = obj({"apiVersion": {"const": "analytics.gateway/v1alpha1"}, "resultId": ID, "executionId": ID, "status": {"enum": ["succeeded", "partial", "failed", "cancelled"]}, "data": arr({"type": "object", "additionalProperties": scalar}), "outputSchema": output_schema, "provenance": provenance, "dataTimestamps": arr(TIME), "executionDurationMs": NONNEG, "quality": quality, "warnings": arr(obj({"code": ID, "message": STR})), "artifacts": arr(obj({"artifactId": ID, "mediaType": STR})), "pagination": obj({"hasMore": {"type": "boolean"}, "nextCursor": {"type": ["string", "null"]}})}, ["apiVersion", "resultId", "executionId", "status", "data", "outputSchema", "dataTimestamps", "executionDurationMs", "quality", "warnings", "artifacts", "pagination"])
    result["allOf"] = [{"if": {"properties": {"status": {"const": "partial"}}, "required": ["status"]}, "then": {"properties": {"warnings": {"minItems": 1}}}}]
    res = {"apiVersion": "analytics.gateway/v1alpha1", "resultId": "result-1", "executionId": "job-synthetic", "status": "succeeded", "data": [{"region": "synthetic-north", "revenue": 42.0}], "outputSchema": {"fields": [{"name": "region", "type": "string", "nullable": False}, {"name": "revenue", "type": "number", "nullable": False}]}, "provenance": {"sources": ["conn-sales"], "semanticRevisions": [{"resourceId": "model-sales", "revision": "rev-1"}], "metricRevisions": [{"resourceId": "metric-revenue", "revision": "rev-1"}], "pipelineRevisions": [{"resourceId": "pipeline-sales", "revision": "rev-1"}], "algorithmVersions": []}, "dataTimestamps": ["2026-01-01T00:00:00Z"], "executionDurationMs": 1, "quality": {"policy": "strict", "completeness": "complete", "freshness": "current", "evaluations": ["synthetic-fixture-only"]}, "warnings": [], "artifacts": [], "pagination": {"hasMore": False, "nextCursor": None}}
    schema("results/result-envelope.schema.json", result, res)
    event = obj({"apiVersion": {"const": "analytics.gateway/v1alpha1"}, "eventId": ID, "type": {"enum": ["metric.threshold", "dataset.quality", "pipeline.completed", "forecast.warning", "anomaly.detected"]}, "organizationId": ID, "workspaceId": ID, "classification": ID, "deduplicationKey": STR, "occurredAt": TIME, "sourceRef": REF, "resultRef": ID, "payload": obj({"summary": STR, "observedValue": {"type": "number"}, "threshold": {"type": "number"}}, ["summary"])})
    schema("events/analytical-event.schema.json", event, {"apiVersion": "analytics.gateway/v1alpha1", "eventId": "event-1", "type": "metric.threshold", "organizationId": "org-synthetic", "workspaceId": "ws-synthetic", "classification": "internal", "deduplicationKey": "metric-revenue-synthetic-1", "occurredAt": "2026-01-01T00:00:00Z", "sourceRef": {"resourceId": "metric-revenue", "revision": "rev-1"}, "resultRef": "result-1", "payload": {"summary": "Synthetic threshold evaluation", "observedValue": 42, "threshold": 40}})
    manifest = obj({"version": {"type": "string", "pattern": "^[0-9]+\\.[0-9]+\\.[0-9]+$"}, "category": {"enum": ["data-connector", "bi-connector", "analytical-algorithm", "pipeline-node", "llm-provider", "visualization", "semantic-pack", "industry-pack", "identity-adapter"]}, "executable": {"type": "boolean"}, "compatibility": obj({"platformApi": STR, "sdkApi": STR}), "capabilities": arr({"enum": ["source.read", "metadata.read", "artifact.read", "artifact.write", "llm.request", "bi.export"]}), "inputSchema": JSON_SCHEMA, "outputSchema": JSON_SCHEMA, "requiredPermissions": arr(ID), "limits": LIMITS, "integrity": obj({"sha256": {"type": "string", "pattern": "^[a-f0-9]{64}$"}, "signatureRef": ID}), "installationState": {"enum": ["available", "verified", "installed", "disabled", "quarantined"]}})
    schema("extensions/extension-manifest.schema.json", envelope("Extension", manifest), sample("Extension", {"version": "0.1.0", "category": "pipeline-node", "executable": True, "compatibility": {"platformApi": "v1alpha1", "sdkApi": "v1alpha1"}, "capabilities": ["artifact.read"], "inputSchema": {"type": "object"}, "outputSchema": {"type": "object"}, "requiredPermissions": ["analytics.execute"], "limits": {"timeoutSeconds": 5, "maxRows": 100, "memoryMiB": 128}, "integrity": {"sha256": "0" * 64, "signatureRef": "synthetic-not-a-signature"}, "installationState": "available"}, "extension-synthetic"))
    connection = obj({"direction": {"const": "inbound"}, "connectorType": {"enum": ["postgresql", "sqlserver", "oracle"]}, "host": {"type": "string", "format": "hostname"}, "port": {"type": "integer", "minimum": 1, "maximum": 65535}, "database": STR, "credentialRef": ID, "tlsRequired": {"const": True}, "readOnly": {"const": True}})
    schema("resources/connector-configuration.schema.json", envelope("Connection", connection), sample("Connection", {"direction": "inbound", "connectorType": "postgresql", "host": "db.example.invalid", "port": 5432, "database": "synthetic", "credentialRef": "secret-ref-synthetic", "tlsRequired": True, "readOnly": True}, "conn-sales"))
    package = obj({"packageVersion": STR, "resources": arr(obj({"path": {"type": "string", "pattern": "^resources/[a-z0-9._-]+\\.json$"}, "resourceRef": REF, "sha256": {"type": "string", "pattern": "^[a-f0-9]{64}$"}}), 1), "dependencies": arr(REF), "secretBindingsRequired": arr(ID), "containsBusinessData": {"const": False}})
    schema("resources/resource-package.schema.json", envelope("ResourcePack", package), sample("ResourcePack", {"packageVersion": "0.1.0", "resources": [{"path": "resources/model-sales.json", "resourceRef": {"resourceId": "model-sales", "revision": "rev-1"}, "sha256": "0" * 64}], "dependencies": [], "secretBindingsRequired": ["secret-ref-synthetic"], "containsBusinessData": False}, "pack-synthetic"))
    assistant = obj({"description": STR, "systemInstructions": STR, "providerRef": ID, "model": STR, "allowedTools": arr(REF), "allowedSemanticModels": arr(REF), "context": obj({"maxMessages": POS, "allowMetadataExposure": {"type": "boolean"}, "allowDataExposure": {"type": "boolean"}}), "conversationRetentionDays": NONNEG, "memoryEnabled": {"type": "boolean"}, "responseFormat": {"enum": ["text-with-evidence", "structured"]}, "sharing": arr(ID)})
    schema("resources/assistant.schema.json", envelope("Assistant", assistant), sample("Assistant", {"description": "Synthetic analytics assistant", "systemInstructions": "Use authorized tools and cite result evidence; never infer privileges.", "providerRef": "provider-local-synthetic", "model": "model-synthetic", "allowedTools": [{"resourceId": "tool-revenue", "revision": "rev-1"}], "allowedSemanticModels": [{"resourceId": "model-sales", "revision": "rev-1"}], "context": {"maxMessages": 10, "allowMetadataExposure": False, "allowDataExposure": False}, "conversationRetentionDays": 0, "memoryEnabled": False, "responseFormat": "text-with-evidence", "sharing": []}, "assistant-sales"))
    # Human-friendly category examples are copies mapped to the same authoritative schemas.
    aliases = {"semantic-models/model-sales.json": "semantic-model", "metrics/revenue.json": "metric", "pipelines/sales.json": "pipeline", "mcp-tools/revenue.json": "analytical-tool", "policies/sales.json": "policy"}
    mapping = {path: {"schema": item["schema"]} for path, item in FIXTURES.items()}
    for alias, original in aliases.items():
        item = FIXTURES[f"examples/resources/{original}.example.json"]
        write("examples/" + alias, json.dumps(item["value"], indent=2))
        mapping["examples/" + alias] = {"schema": item["schema"]}
    write("examples/schema-map.json", json.dumps(mapping, indent=2))
    write("examples/sample-data/synthetic-sales.json", json.dumps([{"region": "synthetic-north", "amount": 42.0}], indent=2))
    contract_docs()


CONTRACT_TEXT = {
"contract-conventions": """## Normative draft conventions

JSON Schema Draft 2020-12 is the structural baseline; all contracts are unimplemented `v1alpha1` drafts. JSON uses camelCase, UTF-8, UTC RFC3339 timestamps and explicit IDs. Resource references always pair resourceId with immutable revision for executable dependencies. Tenant identity is verified server-side and never inferred from schema-valid metadata.

Known fields are closed using additionalProperties=false, except explicitly dynamic row/input/schema objects. Validate nested input/output schemas with the JSON Schema validator and then enforce referential integrity, authorization, quotas and classification in application services. Common envelope validation alone never validates a kind-specific spec.

## Transport and compatibility

Use sanitized stable errors and opaque scoped pagination. Breaking draft changes require revision notes and updated fixtures; stable contracts later require versioned migration and compatibility tests. No SDK/spec version or protocol compatibility is approved by these drafts.""",
"resource-schema": """## Resource envelope

apiVersion, kind, metadata and spec are required. Metadata contains stable id/name, organizationId, optional workspaceId and ownerId; organization-only resources omit workspaceId. Labels are string annotations, not authority. Executable references pair resourceId/revision; secret references remain opaque local bindings and never contain credential values.

The [common schema](../../schemas/resources/resource.schema.json) enumerates Connection, Dataset, SemanticModel, Metric, Pipeline, AnalyticalTool, MCPEndpoint, BIPublication, Monitor, Dashboard, Policy, Assistant, Extension and ResourcePack. Only the kinds with specific schemas in this foundation have draft spec validation. Other kinds require owner-specific schemas before import can be enabled.

Validate ownership, scope, revision existence, source rights and publishing mode separately. Standard packages contain definitions, not business data.""",
"resource-package-schema": """## Manifest and import contract

A ResourcePack manifest lists relative resource paths, pinned resource references, digests, dependencies, required secret bindings and a false containsBusinessData assertion. The [schema](../../schemas/resources/resource-package.schema.json) is a draft refinement, not a fully implemented archive format. Zero-digest examples are explicitly synthetic and must fail real integrity verification.

Preview resolves dependencies and resource ID mapping, detects cycles/conflicts, validates schema migrations and checks all owner permissions/publishing policies. Reject traversal/absolute paths, symlinks, archive bombs, unexpected executable content and embedded secrets. User chooses a conflict strategy before apply; no hidden overwrite.

Apply through owning contexts, with explicit per-context transactions and compensation/reconciliation plan for multi-context imports. Atomicity across all resources remains an open decision; do not claim a distributed transaction. No plaintext secrets, tokens, private keys or raw enterprise data may be bundled.""",
"semantic-dsl": """## Three-level model

The [draft schema](../../schemas/semantic/semantic-model.schema.json) separates physical connection/table/typed-column mapping, logical entities/attributes/grain/relationships and business concepts. Dependencies are explicit pinned references. Logical names must resolve to permitted physical mappings; validate unique names, column existence and relationship cardinality.

Resolve shared organization revisions and workspace extensions without mutating upstream definitions. Ambiguous join paths and grain multiplication require explicit model changes. Never serialize DuckDB/Polars/Ibis expressions as canonical DSL. [Example](../../examples/semantic-models/model-sales.json) uses only a single-source synthetic regional aggregate; time semantics and advanced calculations require future versioned extensions.""",
"metric-dsl": """## Metric definition

The [draft schema](../../schemas/semantic/metric.schema.json) binds a semantic revision, entity, attribute, aggregation, dimensions and unit. Initial operations are sum/count/avg/min/max. Validate type compatibility, grain, null/division behavior and dimensional availability before compilation. Formula trees, time intelligence and metric-on-metric dependencies require reviewed extensions rather than arbitrary SQL strings.

Certification is optional metadata under policy, not mandatory for all metrics. A published metric does not grant source or export rights. See [example](../../examples/metrics/revenue.json) and [metrics specification](../05-subsystems/metrics-engine.md).""",
"query-dsl": """## Semantic request

The [query schema](../../schemas/query/semantic-query.schema.json) includes semantic revision, metric revisions, dimensions, typed filters, optional sorting, bounded limit and quality policy. All references must be compatible and currently authorized. Bind values rather than interpolate expressions. Logical validation checks types, attribute scope, aggregation and sort fields.

Direct SQL is a separate API request variant with dialect, connection revision, SQL text, typed bound parameters and limits. It uses the same policy/planning/result architecture, but has no arbitrary SQL field in the semantic DSL. AST validation and safe-function policies are mandatory. Cross-source federation and time-range expression extensions remain validation items.""",
"pipeline-dsl": """## Typed DAG

The [pipeline schema](../../schemas/pipeline/pipeline.schema.json) declares nodes, named port edges, parameter schema and execution limits. Each P0 node type has a closed configuration schema; code/URL/shell nodes do not exist. Schema validation must be followed by unique-ID, edge existence, cycle, port/type, join/grain and policy checks.

DatasetInput/SemanticQuery/MetricInput produce datasets; Filter/SelectColumns/Join/Aggregate/Sort/Calculate transform them; Chart produces a visualization artifact; StructuredOutput produces governed structured data. Join requires left/right inputs. Graph layout is UI metadata, not execution order. Parameters bind only schema-approved values, not node code. See [example](../../examples/pipelines/sales.json).""",
"analytical-tool-dsl": """## Tool publication

The [tool schema](../../schemas/tools/analytical-tool.schema.json) defines metadata stable ID, displayName, description, toolType, sourceRef revision, input/output JSON Schemas, requiredPermissions, limits and dataExposurePolicy. Required permissions restrict callers; they never grant rights. The source must be a validated analytical resource, not embedded code or a URL.

Logical endpoint [schema](../../schemas/tools/mcp-endpoint.schema.json) binds tools, identity requirements, consumers/models, rate/result limits, policy and audit. Empty allowedModels means no model-specific allow rule is configured, not anonymous identity or unlimited data exposure. Validate protocol tool-name mapping after SDK/spec selection. Discovery and execution both reauthorize.""",
"policy-dsl": """## Decision input and portable rules

The [policy schema](../../schemas/policies/policy.schema.json) supports explicit permit/deny rules with scoped subjects/actions/resources, typed attribute conditions and obligations. This is a minimal draft authoring shape, not an OPA/Rego compatibility claim. Wildcards are not implicit. Current trusted attributes come from authoritative identity/resource sources.

Combine platform/organization/workspace/user constraints by intersection; explicit deny wins; no matching permit or missing required attribute denies. Validate obligation values by obligation type and reject unsupported enforcement. Rich row predicate expressions and policy simulation/explanation format require a reviewed typed extension before implementation.""",
"execution-plan": """## Product-owned plan

Logical operators include source scan, projection, predicate, join, aggregation, sort, calculation and bounded output. Every operator carries typed input/output, source/revision references, mandatory policy obligations and classification. Physical plan nodes add engine/capability choice, authorized location, resource budget and transfer/materialization decisions.

An engine adapter must accept only supported operators, preserve obligations and return typed output or UNSUPPORTED_CAPABILITY. Routing considers location, permissions, freshness, complexity, cost, resources, sovereignty and source policy. Explain plans are separately filtered metadata. A machine schema for physical plans awaits engine PoCs; no engine object is a public contract.""",
"execution-job": """## Job lifecycle

The [job schema](../../schemas/query/execution-job.schema.json) binds caller scope, immutable target revision, validated inputs, policy decision reference, limits, deadline, idempotency key and correlation. State transitions: accepted → queued → running → succeeded/failed/cancelled; cancellation may terminate accepted/queued work. Attempts have separate IDs/leases and cannot resurrect terminal jobs.

Queue is at-least-once. Deduplicate acceptance by tenant+caller+idempotency key+request digest; key reuse with another digest conflicts. Reauthorize at dispatch and output delivery; policyDecisionId is evidence, not an evergreen permit. Secrets never enter the message. Handle retry/cancellation/deadline races and clean intermediates.""",
"execution-result": """## Runtime completion contract

Workers return job/attempt ID, terminal state, typed output/artifact references, timing, safe error/quality information and provenance. Execution Management verifies lease/attempt freshness before accepting completion; duplicate or late completions cannot replace an accepted result.

Result Management assembles the [common envelope](result-envelope.md), validates output against the planned schema and applies output policy. A succeeded computation can still fail delivery authorization; never treat execution success as permission to expose bytes. Failed/cancelled executions must not include protected partial rows unless a separately authorized partial-result policy permits them.""",
"result-envelope": """## Common analytical output

The [schema](../../schemas/results/result-envelope.schema.json) carries resultId, executionId, status, structured rows, output schema, optional authorized provenance, data timestamps, duration, quality/completeness/freshness, optional uncertainty, warnings, artifacts and pagination. Provenance can identify sources, semantic/metric/pipeline revisions and algorithm versions only when disclosure is allowed.

Validate each row against outputSchema fields and planned types after masking. Cross-field invariants require application checks: partial/stale/unknown results require visible warnings; strict policy cannot deliver incomplete required data; hasMore must agree with nextCursor; uncertainty bounds must be ordered. Previous-result fallback retains original data/execution timestamps and explicit staleness, never a false current timestamp. Artifact references are opaque, not public object URLs.""",
"connector-contract": """## Inbound versus outbound

Inbound interface operations: testConnection, discoverCapabilities, discoverMetadata/schema/relationships, sample, profile, detectQuality/sensitivity/drift, incrementalRead where supported, monitor and cancel. Every operation declares required permissions and capability support. [Initial SQL connection configuration](../../schemas/resources/connector-configuration.schema.json) requires TLS/readOnly and credentialRef; flags alone do not prove source enforcement.

Outbound adapters accept only governed analytical datasets/metrics/events for approved consumers and destinations, with separate export and cache rights. No inbound interface includes insert/update/delete or arbitrary external requests. Native driver errors are normalized and secrets redacted. Version connectors and integration-test each database dialect/driver before support claims.""",
"analytical-node-contract": """## Node descriptor and execution port

Each node declares stable nodeType/version, typed named inputs/outputs, closed configuration schema, supported analytical capabilities, required permissions, CPU/memory/time limits, execution/cancellation contract and error behavior. Runtime validates configured type and input schemas before scheduling; capabilities are enforced by broker/sandbox.

Execute accepts scoped dataset handles, bound parameters and cancellation token and yields typed dataset/artifact handles plus quality metadata. No node receives ambient platform credentials or unrestricted network/shell. Required input failure cancels dependent nodes; permitted best-effort nodes must label incomplete output. Contract tests cover schema mismatch, nulls, joins, cancellation and resource denial.""",
"extension-manifest": """## Integrity and compatibility

The [manifest schema](../../schemas/extensions/extension-manifest.schema.json) records stable resource ID, semantic version, category, executable flag, API compatibility, capabilities, input/output schemas, permissions, limits, integrity/signature reference and installation state. The all-zero digest and synthetic signature reference in the example are shape fixtures only, not verified packages.

Verify actual bytes, trusted signer and compatible platform/SDK versions before install. Installation state is authoritative server state and cannot be self-granted by importing installed=true equivalents. No-Code resource packs do not become executable permission grants; Low-Code/Pro-Code require enforced isolation. Update/rollback revalidates trust, dependencies and authorization.""",
"llm-provider-contract": """## Provider-neutral interface

Provider request contains sanitized messages/context, model configuration, permitted tool descriptors, token/time budget and cancellation handle. Response normalizes message parts, tool-call proposals, usage and safe provider errors. Streaming must preserve policy and cancellation; no provider can directly invoke sources.

Resolve provider credentials through secret ports and authorize destination plus metadata/sample/result exposure before each send. Adapters may cover OpenAI-compatible/cloud/self-hosted/enterprise/local providers only after integration tests. No authoritative calculation is accepted from a model response; evidence refers to governed analytics executions.""",
"event-envelope": """## Analytical event

The [event schema](../../schemas/events/analytical-event.schema.json) defines eventId/type, scope, classification, deduplicationKey, occurredAt, pinned source, result reference and bounded analytical payload. Domain change events and external analytical events are different contracts. Event data must be filtered for each authorized recipient.

Delivery is at-least-once with event/recipient deduplication, bounded retries, delivery history and dead-letter handling. Authenticate webhook destinations, prevent SSRF and verify consumer identity; publication and delivery each require permission. Event receipt grants no gateway authority for subsequent operational actions.""",
"error-contract": """## Stable sanitized error

JSON object: `code` (stable machine identifier), `message` (safe explanation), `correlationId`, optional `details` (allowlisted field errors) and `retryable` boolean. Proposed codes: INVALID_ARGUMENT, UNAUTHENTICATED, NOT_FOUND, FORBIDDEN, CONFLICT, POLICY_UNAVAILABLE, UNSUPPORTED_CAPABILITY, LIMIT_EXCEEDED, DEADLINE_EXCEEDED, CANCELLED and INTERNAL_ERROR.

REST mapping: 400/422 validation, 401 authentication, non-disclosing 404 or 403 authorization, 409 optimistic/idempotency conflict, 429 admission limits, 503 unavailable dependency; asynchronous execution errors are in job status. Never return raw SQL/parameters, driver stack, credentials or hidden resource names. MCP maps to selected protocol errors after compatibility validation.""",
"pagination-contract": """## Scoped opaque cursors

Page metadata contains hasMore and nextCursor; terminal pages use false/null. Cursors bind organization/workspace, subject or effective policy fingerprint, query/result identity, sort/snapshot and expiry. Integrity-protect cursor contents and reject tampering, foreign scope or stale authorization.

Never expose database offsets or internal object paths as authority. Stable result snapshots avoid changing rows between pages; live query pagination requires explicitly documented consistency. Every page rechecks output policy, masking and result retention. Page size is bounded by caller and deployment limits.""",
"versioning-contract": """## Separate version axes

apiVersion identifies resource schema semantics; immutable revision identifies a definition snapshot; optimistic edit version protects concurrency; publication points at a revision; engine/algorithm/connector version identifies implementation provenance. Do not equate any of these with a product release version.

Draft alpha changes may break only with review, changelog, fixture updates and migration notes. Stable major versions require explicit backward-compatibility policy and consumer tests. Reject unknown versions rather than silently reinterpret them. Migrations never copy secret values or bypass current import/publishing permissions; reproducible executions retain original revisions.""",
}


def contract_docs() -> None:
    for slug, body in CONTRACT_TEXT.items():
        put("06-contracts", slug, body)


API = {
"authentication": ("Identity Management", "POST /api/v1/auth/sessions; DELETE /api/v1/auth/sessions/current; GET /api/v1/auth/me", "issuer/session input → verified identity and scoped memberships", "Authentication endpoints have explicit rate/replay protection; no public organization-admin enrollment."),
"organization": ("Organization Management", "POST /api/v1/organizations; GET /api/v1/organizations; POST /api/v1/organizations/{orgId}/members", "organization or membership command → versioned organization/member view", "Create requires platform create authority; list filters authorized organizations and never enumerates foreign memberships."),
"workspace": ("Organization Management", "POST /api/v1/organizations/{orgId}/workspaces; GET /api/v1/organizations/{orgId}/workspaces; POST /api/v1/workspaces/{workspaceId}/members", "workspace/member command → scoped workspace view", "Resolve organization from authoritative workspace ownership; deny mismatched route/body scope."),
"connector": ("Data Connectivity", "POST /api/v1/workspaces/{workspaceId}/connections; POST /api/v1/connections/{id}/tests; POST /api/v1/connections/{id}/discoveries", "Connection definition or discovery operation → connection view or job reference", "Connection edit/test/discovery/read/sample each need the matching grant; no secret values in returned views."),
"catalog": ("Data Catalog", "GET /api/v1/workspaces/{workspaceId}/catalog/assets; GET /api/v1/catalog/assets/{id}", "authorized filter/cursor → asset metadata and schema observations", "Catalog read is filtered; metadata discovery is not implied by list access or source read."),
"semantic": ("Semantic Modeling", "POST /api/v1/workspaces/{workspaceId}/semantic-models; POST /api/v1/semantic-models/{id}/validate; POST /api/v1/semantic-models/{id}/publications", "SemanticModel envelope/revision → diagnostics or pinned publication", "Publish requires accessible dependency closure and model.publish, never automatic approval by an AI suggestion."),
"metrics": ("Business Metrics", "POST /api/v1/workspaces/{workspaceId}/metrics; POST /api/v1/metrics/{id}/validate; POST /api/v1/metrics/{id}/publications", "Metric envelope → validated metric/revision view", "Validate grain/unit/semantic revision; certification remains optional and does not grant execution rights."),
"query": ("Analytical Query", "POST /api/v1/workspaces/{workspaceId}/queries/semantic; POST /api/v1/workspaces/{workspaceId}/queries/sql; POST /api/v1/workspaces/{workspaceId}/saved-queries", "semantic DSL or SQL request {connectionRef,dialect,sql,parameters,limits} → result or execution reference", "SQL requires explicit sql.execute and AST enforcement; external AI default deny. Same row/column and output policy applies to both routes."),
"pipeline": ("Analytics Pipeline", "POST /api/v1/workspaces/{workspaceId}/pipelines; POST /api/v1/pipelines/{id}/validate; POST /api/v1/pipelines/{id}/executions", "Pipeline envelope or pinned revision/parameters → diagnostics/job reference", "Reject cycle/type/operational-node violations server-side even if UI accepts the graph."),
"execution": ("Execution Management", "GET /api/v1/executions/{id}; POST /api/v1/executions/{id}/cancel", "execution ID or cancellation command → scoped job status", "Read/cancel require own or explicitly delegated job rights; cancellation is idempotent and late completion cannot resurrect a terminal job."),
"result": ("Result Management", "GET /api/v1/results/{id}; GET /api/v1/results/{id}/pages; POST /api/v1/results/{id}/exports", "result ID/cursor/export destination → envelope/page or export job", "Result read, provenance read and export differ. Every page reauthorizes; artifact handles are opaque and scoped."),
"tool": ("AI Tool Management", "POST /api/v1/workspaces/{workspaceId}/tools; POST /api/v1/tools/{id}/publications; POST /api/v1/tools/{id}/invocations", "AnalyticalTool envelope or typed inputs → publication or execution", "Publishing never grants source rights; discovery and execution intersect current caller policy with tool restrictions."),
"mcp": ("AI Tool Management", "POST /api/v1/workspaces/{workspaceId}/mcp-endpoints; protocol transport at /mcp/{slug}", "MCPEndpoint definition or negotiated MCP message → filtered descriptors/governed result", "Transport/session/auth details must match selected specification and official SDK; protocol compatibility remains unverified."),
"assistant": ("AI Assistant", "POST /api/v1/workspaces/{workspaceId}/assistants; POST /api/v1/assistants/{id}/conversations; POST /api/v1/conversations/{id}/messages; DELETE /api/v1/conversations/{id}", "Assistant definition or message → scoped conversation/evidence response", "Authorize conversation history and provider egress independently; no new model privileges or unrestricted tool calls."),
"bi": ("BI Integration", "POST /api/v1/workspaces/{workspaceId}/bi-publications; POST /api/v1/bi-publications/{id}/extracts", "BI publication or extraction request → governed dataset/export job", "P1 routes disabled until adapter and downstream export/cache policies are validated; no protocol support inferred."),
"monitoring": ("Intelligence Monitoring", "POST /api/v1/workspaces/{workspaceId}/monitors; GET /api/v1/monitors/{id}/evaluations", "monitor definition → revision/evaluation history", "Continuous monitoring/event delivery P2; scheduled analytics P1. Definitions cannot contain operational actions."),
"policy": ("Data Governance", "POST /api/v1/organizations/{orgId}/policies; POST /api/v1/policies/{id}/simulations; POST /api/v1/policies/{id}/publications", "Policy envelope or synthetic decision context → diagnostics/safe explanation", "Prevent policy self-escalation, preserve organization precedence and never expose hidden source predicates in unauthorized explanations."),
"extension": ("Extension Management", "GET /api/v1/extensions; POST /api/v1/extensions/{id}/installations; POST /api/v1/installations/{id}/disable", "manifest/trust request → installation state", "Third-party install is P2; reject until actual integrity, compatibility and sandbox enforcement are approved."),
"configuration": ("Configuration Management", "POST /api/v1/workspaces/{workspaceId}/exports; POST /api/v1/workspaces/{workspaceId}/imports/preview; POST /api/v1/imports/{id}/apply", "resource selection or ResourcePack → sanitized package/preview/apply status", "P1 operations; no raw business data or credentials. Preview does not authorize apply; revalidate scope/conflicts and owner permissions."),
}


def api_docs() -> None:
    put("07-api", "api-conventions", """## Status and routing

These are draft REST interface specifications, not implemented endpoints or generated OpenAPI. `/api/v1` is the proposed transport namespace; resource schemas remain `v1alpha1`. All routes require verified identity except explicitly approved authentication initiation/health endpoints. Resolve tenant scope from trusted membership and authoritative resource ownership, not path/body values alone.

## Request and response rules

JSON request bodies use versioned contracts. Return 201 for created definitions, 200 for synchronous views/results, 202 plus execution/status link for accepted jobs and 204 for completed deletion where applicable. Mutations use optimistic version/If-Match and return 409 on conflict. Execution/export/import submission uses tenant+subject-bound idempotency keys and request digests; mismatched reuse conflicts.

Lists use filtered opaque cursors; non-disclosing 404 may replace 403. Standard error fields are code/message/correlationId/retryable and safe details. Add request size/rate limits and audit correlation. Authorization is enforced again at dispatch and output delivery. OpenAPI generation and exact payload/operation IDs are implementation gates, not compatibility claims.

See [errors](../06-contracts/error-contract.md), [pagination](../06-contracts/pagination-contract.md) and [versioning](../06-contracts/versioning-contract.md).""")
    for slug, (owner, routes, shape, constraints) in API.items():
        put("07-api", slug + "-api", f"""## Ownership and routes

Owner: {owner}. Proposed operations: `{routes}`.

## Payload and result

{shape}. Validate against the [contract catalogue](../06-contracts/contract-conventions.md) and resource-specific schemas before application validation. List/read response DTOs must omit secret references where even their identifiers are restricted.

## Authorization and invariants

{constraints} Tenant/workspace and referenced-revision checks precede effects. Return filtered results; never rely on route visibility as enforcement.

## Error, concurrency and audit behavior

Use [API conventions](api-conventions.md). Invalid shape/reference yields sanitized validation/not-found errors, stale edit versions yield conflict, unavailable policy fails closed. Record actor, scope, action, resource/revision, decision, outcome and correlation. Do not expose hidden resource names or underlying driver messages.

## Contract acceptance

For each operation test valid scoped input, malformed/unknown fields, foreign ID, revoked permission, repeated mutation key and unavailable dependency. Assert no protected effect/output on denial. Exact OpenAPI bodies and protocol fixtures must be reviewed before implementation; this page is not a running API.
""")
