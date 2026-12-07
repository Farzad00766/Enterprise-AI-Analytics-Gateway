# Governance Center

Status: draft engineering specification; no production implementation exists.

## Feature ownership

Owner: Data Governance. P0 basic role/policy management and audit; advanced designer features later. No UI is implemented.

## Required surfaces

Role/group grants, typed policy designer, simulation, classification, masking, sharing and audit views. Keep route/controller, API adapter, form/DSL mapping and presentational components separate.

## Security and validation

Prevent self-escalation and show organization constraints as non-relaxable; simulation explanations must redact hidden data. Render server diagnostics by field/node without exposing driver internals. Handle conflict without overwriting user drafts.

## Acceptance

An authorized synthetic fixture can complete the authoring/exploration journey without source changes. A denied/foreign resource is unavailable, tenant switches clear sensitive state, keyboard navigation works, and stale/partial output is visibly labelled. Test server enforcement independently of UI restrictions. See [frontend architecture](frontend-architecture.md) and [MVP scenario](../12-mvp/mvp-acceptance-criteria.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
