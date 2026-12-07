# Oracle AI Integration

Status: draft engineering specification; no production implementation exists.

## Integration boundary

Oracle AI is an external automation/orchestration consumer, not Oracle Database and not an embedded component of this product. It can consume MCP, versioned REST, governed webhooks/events and future SDK/adapter integrations. No Oracle AI-specific type belongs in generic domain contracts.

## Identity and delivery

Register a service identity or delegated user subject with explicit workspace and tool grants. Authenticate every request; enforce resource/source/output policies. Events carry classified analytical facts only and require destination authorization and retry/deduplication behavior. Oracle AI decides and performs subsequent actions outside the gateway.

## Verification

P0 prove generic REST/MCP interoperability with a compatible client fixture and independent gateway operation when Oracle AI is disconnected. Actual Oracle AI product/version compatibility remains unverified until a dedicated adapter test exists.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
