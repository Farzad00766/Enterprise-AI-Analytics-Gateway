# Execution Architecture

Status: draft engineering specification; no production implementation exists.

## Ordered query stages

1. Normalize request.
2. Resolve identity and tenant context.
3. Authorize action/resource.
4. Parse query.
5. Resolve semantic references where applicable.
6. Apply mandatory policies/obligations.
7. Build logical analytical plan.
8. Evaluate engine capabilities.
9. Route within authorized locality and quotas.
10. Execute under read-only source authority.
11. Validate result schema and quality.
12. Enforce output/masking/export/AI policies.
13. Deliver governed envelope.
14. Record terminal audit fact; earlier denial and execution events are also audited.

## Asynchrony

Execution jobs have immutable inputs and unique attempt IDs. Queue delivery is at-least-once; idempotent job acceptance and leases prevent duplicate logical output. Retry only classified transient failures within limits. Cancellation propagates to driver/worker and artifact cleanup; cancellation races cannot expose an ungoverned completed result.

See [job contract](../06-contracts/execution-job.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

Dispatch preserves separate workload/requester identity and current tenant authority; PostgreSQL job state is authoritative and secure plane channel/capabilities remain VAL-009 candidates. See [authoritative details](../08-security/plane-communication.md).
