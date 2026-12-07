# Security Testing

Status: draft engineering specification; no production implementation exists.

## Adversarial assurance

Build a matrix across tenant/workspace/resource/action/protocol/runtime/output. Include SQL injection/unsafe functions, privilege escalation, secrets, prompt injection, SSRF, malicious plugins, BI/event exfiltration, cache inference and resource exhaustion. Use synthetic data and controlled drivers; perform dependency and deployment scanning after actual dependencies exist.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

No P0 release with unresolved exploitable cross-tenant, source-write or policy-bypass behavior; retain sanitized test evidence and triage owners.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
