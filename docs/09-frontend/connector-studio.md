# Connector Studio

Status: draft engineering specification; no production implementation exists.

## Feature ownership

Owner: Data Connectivity. P0 SQL connections/catalog discovery. No UI is implemented.

## Required surfaces

Connection form, secret-reference picker, safe test status and permission-specific discovery controls. Keep route/controller, API adapter, form/DSL mapping and presentational components separate.

## Security and validation

Never display raw DSN/credential; separate sample/profile/LLM exposure toggles and enforce server policy. Render server diagnostics by field/node without exposing driver internals. Handle conflict without overwriting user drafts.

## Acceptance

An authorized synthetic fixture can complete the authoring/exploration journey without source changes. A denied/foreign resource is unavailable, tenant switches clear sensitive state, keyboard navigation works, and stale/partial output is visibly labelled. Test server enforcement independently of UI restrictions. See [frontend architecture](frontend-architecture.md) and [MVP scenario](../12-mvp/mvp-acceptance-criteria.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
