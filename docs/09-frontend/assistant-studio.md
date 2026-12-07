# Assistant Studio

Status: draft engineering specification; no production implementation exists.

## Feature ownership

Owner: AI Assistant. P0 basic configuration; advanced memory P2. No UI is implemented.

## Required surfaces

Assistant name/instructions/provider/model, allowed tools/models, context, retention/memory, formatting and sharing controls. Keep route/controller, API adapter, form/DSL mapping and presentational components separate.

## Security and validation

No provider credentials in browser; configuration cannot elevate caller; outbound metadata/data consent is independently governed. Render server diagnostics by field/node without exposing driver internals. Handle conflict without overwriting user drafts.

## Acceptance

An authorized synthetic fixture can complete the authoring/exploration journey without source changes. A denied/foreign resource is unavailable, tenant switches clear sensitive state, keyboard navigation works, and stale/partial output is visibly labelled. Test server enforcement independently of UI restrictions. See [frontend architecture](frontend-architecture.md) and [MVP scenario](../12-mvp/mvp-acceptance-criteria.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
