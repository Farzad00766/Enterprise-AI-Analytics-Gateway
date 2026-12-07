# Deployment Center

Status: draft engineering specification; no production implementation exists.

## Feature ownership

Owner: Deployment Management. P0 essential status/runbook entry; distributed management P2. No UI is implemented.

## Required surfaces

Inventory, health, approved configuration, versions, upgrade/recovery status and future plane registration. Keep route/controller, API adapter, form/DSL mapping and presentational components separate.

## Security and validation

Operator visibility does not grant data-read rights; never show secrets or expose arbitrary shell actions. Render server diagnostics by field/node without exposing driver internals. Handle conflict without overwriting user drafts.

## Acceptance

An authorized synthetic fixture can complete the authoring/exploration journey without source changes. A denied/foreign resource is unavailable, tenant switches clear sensitive state, keyboard navigation works, and stale/partial output is visibly labelled. Test server enforcement independently of UI restrictions. See [frontend architecture](frontend-architecture.md) and [MVP scenario](../12-mvp/mvp-acceptance-criteria.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
