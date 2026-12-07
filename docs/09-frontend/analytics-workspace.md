# Analytics Workspace

Status: draft engineering specification; no production implementation exists.

## Feature ownership

Owner: Result Management. P0 tables/charts/saved analyses; dashboard builder P1. No UI is implemented.

## Required surfaces

Conversation alongside result tables, charts, metric cards, saved analysis, history, sharing and governed export actions. Keep route/controller, API adapter, form/DSL mapping and presentational components separate.

## Security and validation

Present provenance and freshness/completeness warnings consistently; export needs separate grant; non-AI exploration remains accessible. Render server diagnostics by field/node without exposing driver internals. Handle conflict without overwriting user drafts.

## Acceptance

An authorized synthetic fixture can complete the authoring/exploration journey without source changes. A denied/foreign resource is unavailable, tenant switches clear sensitive state, keyboard navigation works, and stale/partial output is visibly labelled. Test server enforcement independently of UI restrictions. See [frontend architecture](frontend-architecture.md) and [MVP scenario](../12-mvp/mvp-acceptance-criteria.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
