# Event Envelope

Status: draft engineering specification; no production implementation exists.

## Analytical event

The [event schema](../../schemas/events/analytical-event.schema.json) defines eventId/type, scope, classification, deduplicationKey, occurredAt, pinned source, result reference and bounded analytical payload. Domain change events and external analytical events are different contracts. Event data must be filtered for each authorized recipient.

Delivery is at-least-once with event/recipient deduplication, bounded retries, delivery history and dead-letter handling. Authenticate webhook destinations, prevent SSRF and verify consumer identity; publication and delivery each require permission. Event receipt grants no gateway authority for subsequent operational actions.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
