# Hybrid AI Architecture

Status: draft engineering specification; no production implementation exists.

## Optional consumer architecture

Assistants consume existing governed discovery, query, tool and result ports. The platform is fully usable with AI disabled. Provider adapters normalize model requests without inserting provider-specific types into analytics domains.

## Governed context

Reading data does not permit sending metadata or samples to an LLM. Build the minimum authorized context; allowlist destinations and models, constrain retention, scope conversations and treat prompts/tool results as untrusted data. A tool call proposal must pass the same authorization as a human/API request.

## Evidence

Only analytics-core results supply authoritative calculations. Responses cite accessible result/execution references and expose limitations rather than inventing unsupported numbers. See [assistant sequence](../14-diagrams/assistant-execution-sequence.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
