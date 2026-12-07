# Query Workbench

Status: draft engineering specification; no production implementation exists.

## Feature ownership

Owner: Analytical Query. P0 basic workbench. No UI is implemented.

## Required surfaces

Monaco SQL editor, semantic query builder, dataset explorer, history/saved queries, preview, authorized plan view and query-to-tool action. Keep route/controller, API adapter, form/DSL mapping and presentational components separate.

## Security and validation

SQL availability reflects explicit permission; all previews/results run through governed API; do not auto-execute editor text. Render server diagnostics by field/node without exposing driver internals. Handle conflict without overwriting user drafts.

## Acceptance

An authorized synthetic fixture can complete the authoring/exploration journey without source changes. A denied/foreign resource is unavailable, tenant switches clear sensitive state, keyboard navigation works, and stale/partial output is visibly labelled. Test server enforcement independently of UI restrictions. See [frontend architecture](frontend-architecture.md) and [MVP scenario](../12-mvp/mvp-acceptance-criteria.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
