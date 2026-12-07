# Product Boundaries

Status: draft engineering specification; no production implementation exists.

## Analytics-Only by Design

Allowed: authorized reads, semantic interpretation, calculations, dataset processing, statistical analysis, forecasting, anomaly detection, result visualization, analytical publication and governed event delivery. Internal writes to configuration, audit, cache, managed analytical storage and artifacts require explicit policy.

Forbidden: arbitrary external HTTP or shell tools, operational database writes, business record creation/modification, RPA, general-purpose agents/workflows, or sending operational email/SMS. Outbound adapters may deliver governed analytical datasets/events only to configured authorized destinations; this is not an arbitrary HTTP execution facility.

## Enforcement

Read-only source accounts, SQL AST validation, node/tool allowlists, network egress controls and isolated runtime capabilities enforce the boundary. Reject side-effecting SELECT functions, stored procedures and file/network database functions even if credentials appear read-only. External automation consumes an event and independently owns any action.

## Review test

Any proposed node/tool/connector that can perform a business action without producing governed analytical output requires rejection or explicit product-boundary review, not a plugin exception.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
