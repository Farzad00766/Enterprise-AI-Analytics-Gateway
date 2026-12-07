# Mvp Exclusions

Status: draft engineering specification; no production implementation exists.

## Explicit exclusions

No general-purpose automation, external operational writes, arbitrary shell/HTTP tools, RPA, operational emails/SMS, general agents, full BI report replacement or pixel-perfect output. These are product boundaries, not merely deferred features.

P1/P2 deferred features are listed in [scope](mvp-scope.md): BI/dashboard/scheduling/import-export/statistics/materialization enhancements, then advanced/distributed/marketplace capabilities. P0 includes future-safe ports, not empty runnable services or preinstalled dependencies for them. No universal approval workflow, mandatory certification or required replication.

## Scope change control

Adding a deferred feature requires explicit priority review, owning-context contracts, security analysis and acceptance evidence. The existence of a directory, schema draft or candidate library does not authorize implementation or convert a target capability into a mandatory release dependency.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
