# Data Governance Requirements

Status: draft engineering specification; no production implementation exists.

- **GOV-001:** Require distinct authorization for metadata discovery, read, sample, profile, sensitive detection, AI discovery, metadata-to-LLM, samples-to-LLM, cache, materialize and change monitoring.
- **GOV-002:** Apply row/column restrictions, masking and classification through query planning, intermediate storage and every output channel.
- **GOV-003:** Never silently label stale, partial or unknown-freshness output complete/current; apply strict, best-effort or explicitly authorized prior-result fallback.
- **GOV-004:** Sharing a model or metric preserves owner, dependency revisions and source permissions; it never creates data access.
- **GOV-005:** Direct publishing remains available where organization policy permits, with mandatory validation/security checks; human approval is not universal.

Test each permission independently and test restriction propagation across semantic queries, SQL, pipelines, tools and assistants. See [trust framework](../05-subsystems/analytical-trust-framework.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
