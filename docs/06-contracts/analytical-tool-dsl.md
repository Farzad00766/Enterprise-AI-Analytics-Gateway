# Analytical Tool DSL

Status: draft engineering specification; no production implementation exists.

## Tool publication

The [tool schema](../../schemas/tools/analytical-tool.schema.json) defines metadata stable ID, displayName, description, toolType, sourceRef revision, input/output JSON Schemas, requiredPermissions, limits and dataExposurePolicy. Required permissions restrict callers; they never grant rights. The source must be a validated analytical resource, not embedded code or a URL.

Logical endpoint [schema](../../schemas/tools/mcp-endpoint.schema.json) binds tools, identity requirements, consumers/models, rate/result limits, policy and audit. Empty allowedModels means no model-specific allow rule is configured, not anonymous identity or unlimited data exposure. Validate protocol tool-name mapping after SDK/spec selection. Discovery and execution both reauthorize.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
