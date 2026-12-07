# Message Broker

Status: draft engineering specification; no production implementation exists.

## Queue contract

RabbitMQ with Celery is a provisional delivery/worker combination. Domain uses job/event ports, not task decorators. Messages carry scoped IDs, revision refs, deadlines, request digests and correlation, never raw credentials or unapproved samples.

Assume at-least-once delivery. Deduplicate acceptance, lease attempts, reject expired/cross-scope messages and bound retry/dead-letter retention. Per-tenant quotas and broker ACLs complement message validation. Test redelivery, worker death, poison messages, ordering assumptions and cancellation; no exactly-once claim.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
