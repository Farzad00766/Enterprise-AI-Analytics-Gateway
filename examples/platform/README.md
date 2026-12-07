# Synthetic Platform Foundation fixtures

These are schema examples for principal, organization/workspace/membership, roles, explicit scope, context, ownership, secrets and audit. Internal context examples represent server-constructed DTOs, not client-controlled management payloads. IDs, timestamps, provider references and handles are synthetic and unusable as real credentials.

The [canonical map](../schema-map.json) declares each fragment target and expected positive/negative structural outcome. Negative fixtures deliberately omit scope or use invalid types/fields. Schema-valid foreign references, role escalation, expired authorization and provider failure require future semantic/integration tests; they are not proven safe by schema acceptance. See [platform contracts](../../docs/06-contracts/platform-foundation.md) and [critical gates](../../docs/13-development/readiness-gates.md).
