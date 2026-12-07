# System Context

Status: draft engineering specification; no production implementation exists.

## External systems

Humans use the web console; service consumers use REST/MCP; enterprise identity providers authenticate through a platform-owned integration boundary. Read-only enterprise sources supply data. Approved LLMs and BI/event destinations are optional egress destinations with distinct exposure policies. Oracle AI is one external consumer among many.

## Data flows

Management requests create scoped definitions in the control plane. Analytical requests resolve identity and policy, become immutable execution jobs, run in the data plane and return governed envelopes. Metadata, telemetry and results are also subject to sovereignty. See [system context diagram](../14-diagrams/system-context.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
