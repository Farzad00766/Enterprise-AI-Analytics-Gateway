# Security Requirements

Status: draft engineering specification; no production implementation exists.

## Security requirement registry

- **SEC-TENANT-001:** Bind every resource and transient artifact to verified organization/workspace scope; reject cross-scope references at ingress, dispatch and delivery.
- **SEC-POLICY-001:** Organization constraints override less restrictive workspace/user settings; deny wins and unknown attributes deny.
- **SEC-SQL-001:** Validate dialect AST, bind parameters, restrict functions/statements/sources and use read-only accounts; external AI direct SQL defaults off.
- **SEC-EXPOSE-001:** Read, export, AI exposure, BI exposure and materialization require independent decisions.
- **SEC-SECRET-001:** No raw credential appears in standard packages, jobs, logs, API errors or extension ambient state.
- **SEC-PLUGIN-001:** Enforce declared capabilities through runtime isolation/broker controls, not trust in manifests.
- **SEC-AUDIT-001:** Protected changes and analytical access outcomes retain scoped, sanitized audit evidence with integrity and access controls.
- **SEC-AI-001:** Tool execution cannot exceed caller authority; untrusted prompts/results cannot change authorization, egress or retention.

Verification procedures are authoritative in [security testing](../08-security/security-testing.md) and [threat model](../08-security/threat-model.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
