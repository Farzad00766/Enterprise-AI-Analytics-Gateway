# Integration Architecture

Status: draft engineering specification; no production implementation exists.

## Standards and adapters

REST is the management/execution contract baseline. MCP exposes filtered analytical tools, not arbitrary services. OIDC/OAuth integrate identity. Governed events/webhooks and SDK adapters support external consumers. BI protocols remain candidate-specific until integration testing proves behavior.

## Ingress versus egress

Ingress authenticates caller and scopes resource access. Egress separately authorizes destination, classification and data exposure. No generic URL invocation is a tool; configured event/BI delivery is an audited adapter operation. Pin interface versions and use explicit error/result contracts.

MCP SDK/spec selection, Oracle AI adapter behavior and BI support are open validation items, not implementation claims.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
