# Data Classification

Status: draft engineering specification; no production implementation exists.

## Classification handling

Model classification labels and allowed processing/export destinations as organization policy. Preserve/increase restrictions when joining datasets; derived aggregates do not automatically become public. Discovery classification may propose labels but cannot declassify without authorized review. Metadata, logs, prompts, lineage and event payloads also have classifications.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Join differently classified inputs and assert the resulting label/output restriction is at least as restrictive until an approved declassification rule applies.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
