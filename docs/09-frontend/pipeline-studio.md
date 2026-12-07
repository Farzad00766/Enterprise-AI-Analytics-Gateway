# Pipeline Studio

Status: draft engineering specification; no production implementation exists.

## Feature ownership

Owner: Analytics Pipeline. P0 eleven basic analytical node types. No UI is implemented.

## Required surfaces

React Flow graph, typed node palette/config editors, edge diagnostics, parameters, run status and intermediate-result inspection. Keep route/controller, API adapter, form/DSL mapping and presentational components separate.

## Security and validation

Serialize product DAG independently of graph-library layout; invalid/cyclic graphs remain editable but cannot publish/run. Render server diagnostics by field/node without exposing driver internals. Handle conflict without overwriting user drafts.

## Acceptance

An authorized synthetic fixture can complete the authoring/exploration journey without source changes. A denied/foreign resource is unavailable, tenant switches clear sensitive state, keyboard navigation works, and stale/partial output is visibly labelled. Test server enforcement independently of UI restrictions. See [frontend architecture](frontend-architecture.md) and [MVP scenario](../12-mvp/mvp-acceptance-criteria.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
