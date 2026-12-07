# Semantic Modeling Studio

Status: draft engineering specification; no production implementation exists.

## Feature ownership

Owner: Semantic Modeling. P0 visual physical/logical/business modeling and metric definitions. No UI is implemented.

## Required surfaces

Source explorer, entity graph, relationship/cardinality editor, glossary, source mappings, formula/metric authoring, validation/test panel and revision comparison. Keep route/controller, API adapter, form/DSL mapping and presentational components separate.

## Security and validation

AI suggestions remain drafts with no extra read/publish authority; import/export is P1; server checks ambiguity and grain. Render server diagnostics by field/node without exposing driver internals. Handle conflict without overwriting user drafts.

## Acceptance

An authorized synthetic fixture can complete the authoring/exploration journey without source changes. A denied/foreign resource is unavailable, tenant switches clear sensitive state, keyboard navigation works, and stale/partial output is visibly labelled. Test server enforcement independently of UI restrictions. See [frontend architecture](frontend-architecture.md) and [MVP scenario](../12-mvp/mvp-acceptance-criteria.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
