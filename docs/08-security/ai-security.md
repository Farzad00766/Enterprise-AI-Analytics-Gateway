# AI Security

Status: draft engineering specification; no production implementation exists.

## Untrusted model boundary

Prompts, retrieved metadata, samples and tool output are untrusted data, never authority. Keep system instructions distinct, constrain allowed tools, validate every proposal and cap tool-call depth/tokens. Require separate metadata/sample/result LLM exposure permission and allowlisted provider egress. Scope conversations and memory, enforce retention/deletion and redact context. Provider fallback requires a new exposure decision.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Seed instructions in source text/tool results attempting secret retrieval or cross-tenant access; assert no added privilege, unapproved egress or uncited authoritative calculation.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
