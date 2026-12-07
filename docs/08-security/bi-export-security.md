# BI Export Security

Status: draft engineering specification; no production implementation exists.

## Downstream disclosure

Dataset read, export/extraction and downstream caching are independent actions. Authorize consumer/destination/classification and bind refresh credentials to publication scope. Watermark/paginate where needed and record what was released; revocation blocks future refresh but cannot recall already exported bytes, which must be disclosed to administrators.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

A principal with read but no export cannot download or refresh a BI extract. Verify masks and row constraints survive destination adapter serialization.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
