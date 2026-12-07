# Execution Job

Status: draft engineering specification; no production implementation exists.

## Job lifecycle

The [job schema](../../schemas/query/execution-job.schema.json) binds caller scope, immutable target revision, validated inputs, policy decision reference, limits, deadline, idempotency key and correlation. State transitions: accepted → queued → running → succeeded/failed/cancelled; cancellation may terminate accepted/queued work. Attempts have separate IDs/leases and cannot resurrect terminal jobs.

Queue is at-least-once. Deduplicate acceptance by tenant+caller+idempotency key+request digest; key reuse with another digest conflicts. Reauthorize at dispatch and output delivery; policyDecisionId is evidence, not an evergreen permit. Secrets never enter the message. Handle retry/cancellation/deadline races and clean intermediates.

## Durable state and attempt protocol

PostgreSQL owns durable job/request digest, caller/scope, status, current lease/attempt and authorized result manifest. RabbitMQ/Celery are candidate notification/execution adapters; Valkey is candidate cache, never sole authority. Accepted/queued/running transitions use compare-and-swap and attempt fencing. Claim verifies current tenant/delegation, policy, environment/capability and deadline; malformed/foreign/stale messages deny without claiming another organization's job.

Synchronous execution uses the same accepted job and enforcement; if a bounded response window expires, return an asynchronous status reference rather than duplicate work. Retries classify transient source/network/worker errors separately from authorization, schema, policy, unsupported capability and permanent validation failures. Retry only transient cases under one global budget/deadline and fresh authorization. Worker death expires a lease; a replacement attempt cannot let a late old completion publish another result.

Cancellation sets durable intent, invalidates further effect authority, signals driver/worker and records terminal state with cleanup. If completion won atomically before cancellation, return the actual terminal status; if cancellation won, late bytes cannot become a succeeded result. Timeout is a classified terminal failure with explicit reason, not an unbounded retry. Result retention/expiration and prior-result fallback need current read/quality policy, not the submitter's old grants. Exact broker acknowledgements/lease durations/spool behavior remain VAL-002/009/017 PoCs.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
