# Tool Management Studio

Status: draft engineering specification; no production implementation exists.

## Feature ownership

Owner: AI Tool Management. P0 no-code tool publishing and multiple logical endpoints. No UI is implemented.

## Required surfaces

Source/revision picker, input/output schema preview, permissions/limits/exposure editor and logical endpoint binding. Keep route/controller, API adapter, form/DSL mapping and presentational components separate.

## Security and validation

Never generate arbitrary code/HTTP bodies; validate source closure and consumer restrictions before publish. Render server diagnostics by field/node without exposing driver internals. Handle conflict without overwriting user drafts.

## Acceptance

An authorized synthetic fixture can complete the authoring/exploration journey without source changes. A denied/foreign resource is unavailable, tenant switches clear sensitive state, keyboard navigation works, and stale/partial output is visibly labelled. Test server enforcement independently of UI restrictions. See [frontend architecture](frontend-architecture.md) and [MVP scenario](../12-mvp/mvp-acceptance-criteria.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
