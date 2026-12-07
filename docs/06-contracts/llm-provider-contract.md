# LLM Provider Contract

Status: draft engineering specification; no production implementation exists.

## Provider-neutral interface

Provider request contains sanitized messages/context, model configuration, permitted tool descriptors, token/time budget and cancellation handle. Response normalizes message parts, tool-call proposals, usage and safe provider errors. Streaming must preserve policy and cancellation; no provider can directly invoke sources.

Resolve provider credentials through secret ports and authorize destination plus metadata/sample/result exposure before each send. Adapters may cover OpenAI-compatible/cloud/self-hosted/enterprise/local providers only after integration tests. No authoritative calculation is accepted from a model response; evidence refers to governed analytics executions.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
