# Job Execution

Status: draft engineering specification; no production implementation exists.

## Worker topology

Separate query, analytics, extension, background job and scheduler processes. Background jobs may use control-plane application entrypoints without sharing request workers. Scheduler is P1. Queue adapters submit immutable scoped jobs to Execution Management; direct Celery task invocation cannot bypass policy.

Use admission quotas, attempt leases, deadlines, cooperative/forced cancellation and cleanup. Revalidate at dispatch and delivery. A crashed worker's attempt becomes failed/expired before another accepted attempt can complete logically. See [execution job](../06-contracts/execution-job.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
