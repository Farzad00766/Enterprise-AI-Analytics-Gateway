# Mvp Release Checklist

Status: draft engineering specification; no production implementation exists.

## Release gates (all pending implementation)

- [ ] Foundation architecture, contracts and proposed refinements reviewed.
- [ ] Each P0 acceptance step and denial scenario has executed evidence.
- [ ] Initial connector/dialect and selected MCP SDK/spec compatibility verified.
- [ ] Dependency versions, licenses, SBOM, provenance and offline artifacts approved.
- [ ] Tenant/RLS/pool/cache/queue/object/conversation isolation and secret controls verified.
- [ ] Policy outage, revocation, cancellation, quotas and audit integrity tested.
- [ ] On-premise installation, upgrade and key-aware backup/restore rehearsed.
- [ ] Operator-approved workload targets, production SLOs and RPO/RTO documented.
- [ ] Private vulnerability reporting process/contact and support responsibilities approved.
- [ ] No mandatory LLM/Oracle AI dependency; no unimplemented feature or compatibility claim in release notes.
- [ ] P1/P2 features are disabled unless separately accepted; open issues have explicit release disposition.

See [acceptance criteria](mvp-acceptance-criteria.md) and [validation register](../13-development/open-issues-and-validation.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
