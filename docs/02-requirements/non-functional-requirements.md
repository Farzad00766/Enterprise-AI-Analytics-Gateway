# Non Functional Requirements

Status: draft engineering specification; no production implementation exists.

## Mandatory quality constraints

- **NFR-SEC-001:** All protected entry, execution and delivery points fail closed on unavailable identity/policy or unenforceable obligations; prove with injected outages.
- **NFR-ISO-001:** A principal cannot retrieve foreign tenant/workspace data through metadata, queue, DB, cache, artifact, result, event or conversation paths; test each surface.
- **NFR-PORT-001:** Core analytics execute without Oracle AI or an LLM; perform disconnected end-to-end runs.
- **NFR-TRACE-001:** Every successful execution resolves immutable definition revisions and emits accessible provenance plus sanitized audit correlation.
- **NFR-RES-001:** Cancellation, retries, row/time/memory/concurrency quotas and temporary-artifact cleanup are testable per runtime and cannot be bypassed by nested DAG jobs.
- **NFR-OPS-001:** Installation, upgrade, backup and restore runbooks must be rehearsed before P0 release; no deployment support claim without recorded evidence.

## Targets awaiting approval

Latency percentiles, concurrency, dataset scale, availability, retention, recovery point/time and capacity targets are intentionally unassigned. Define a reference workload and operator requirements in [capacity planning](../10-infrastructure/capacity-planning.md) before publishing numerical SLOs.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
