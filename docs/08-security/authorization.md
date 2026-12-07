# Authorization

Status: draft engineering specification; no production implementation exists.

## Explicit authority

Combine role permissions, trusted attributes, resource grants, source rights and organization constraints. Distinguish discover/read/edit/execute/sample/export/AI-expose/BI-expose/materialize/tool-publish/model-publish/extension-install/monitor/event-publish. Deny precedence and scope binding are mandatory. Resource ownership and admin roles are not universal data permissions.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Use a permission matrix that changes only one independent grant per case; read-only users must fail export and AI exposure.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
