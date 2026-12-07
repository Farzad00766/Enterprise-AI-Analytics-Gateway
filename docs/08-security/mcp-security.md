# MCP Security

Status: draft engineering specification; no production implementation exists.

## Tool disclosure and invocation

Authenticate each logical endpoint and filter tool discovery by workspace, caller, model/consumer rules and source access. Reauthorize invocation, input schemas, revision binding and output exposure; do not trust a previously cached tool list. Separate stable internal tool IDs from protocol-compatible names through a validated mapping. Use the selected official SDK only after protocol tests.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Hidden tool names must not appear in list/error/log responses to unauthorized clients; stale descriptors and forged endpoint context must not invoke tools.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
