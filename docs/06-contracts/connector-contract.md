# Connector Contract

Status: draft engineering specification; no production implementation exists.

## Inbound versus outbound

Inbound interface operations: testConnection, discoverCapabilities, discoverMetadata/schema/relationships, sample, profile, detectQuality/sensitivity/drift, incrementalRead where supported, monitor and cancel. Every operation declares required permissions and capability support. [Initial SQL connection configuration](../../schemas/resources/connector-configuration.schema.json) requires TLS/readOnly and credentialRef; flags alone do not prove source enforcement.

Outbound adapters accept only governed analytical datasets/metrics/events for approved consumers and destinations, with separate export and cache rights. No inbound interface includes insert/update/delete or arbitrary external requests. Native driver errors are normalized and secrets redacted. Version connectors and integration-test each database dialect/driver before support claims.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
