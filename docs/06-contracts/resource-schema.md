# Resource Schema

Status: draft engineering specification; no production implementation exists.

## Resource envelope

apiVersion, kind, metadata and spec are required. Metadata contains stable id/name, organizationId, optional workspaceId and ownerId; organization-only resources omit workspaceId. Labels are string annotations, not authority. Executable references pair resourceId/revision; secret references remain opaque local bindings and never contain credential values.

The [common schema](../../schemas/resources/resource.schema.json) enumerates Connection, Dataset, SemanticModel, Metric, Pipeline, AnalyticalTool, MCPEndpoint, BIPublication, Monitor, Dashboard, Policy, Assistant, Extension and ResourcePack. Only the kinds with specific schemas in this foundation have draft spec validation. Other kinds require owner-specific schemas before import can be enabled.

Validate ownership, scope, revision existence, source rights and publishing mode separately. Standard packages contain definitions, not business data.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

Dataset, BIPublication, Monitor and Dashboard now have minimal boundary schemas and fixtures. Full kind semantics and enablement remain VAL-019; import/export is P1, dashboard/BI P1 and continuous monitoring P2. See [authoritative details](schema-inventory.md).
