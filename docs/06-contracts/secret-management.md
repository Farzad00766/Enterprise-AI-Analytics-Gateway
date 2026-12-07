# Provider-independent secret contracts

Status: Phase 1 design and schema; VAL-013 remains technical/security validation pending.

## Types and ownership

SecretReference identifies secretId, providerId, explicit scope, immutable secret version and intended purpose. SecretIdentifier and SecretVersion are opaque IDs, not credential strings. SecretProvider is a port with metadata/createBinding/resolveCapability/rotate/revoke/delete operations; domain code cannot import a provider SDK. SecretScope uses explicit platform/organization/workspace shapes. CredentialReference in identity/connection models resolves to a SecretReference through authorized local binding, never by interpolating a DSN.

SecretAccessContext binds validated tenant, separately authenticated workload, purpose, audience, capability and expiry. SecretRotationPolicy defines manual/scheduled rotation and previous-version revocation; exact maximum ages are operator-approved, not default production values. SecretResolutionResult returns a scoped expiring broker handle and permitted operations, not secret bytes to consumers. A trusted source adapter may resolve material at the final connection boundary under a narrow provider API; raw material cannot enter domain DTOs, jobs, plugins or transport responses.

## Lifecycle and failure semantics

1. An authorized operator provisions material through the selected provider's secured channel; ordinary reference-management REST does not accept or return plaintext.
2. createReference validates provider/secret existence and scope/purpose without granting data access.
3. Before resolve, validate requester/source action, workload audience, scope, version, expiry, destination and mandatory audit intent.
4. Broker a least-privilege short-lived handle; if a provider only supports static credentials, keep bytes in trusted adapter memory and rotate/revoke through the provider. Do not promise dynamic credentials for unsupported providers.
5. Rotation records a new binding/version, validates consumers, then follows configured overlap/revocation policy. Never overwrite historical secret reference identity with returned plaintext.
6. Expiration/revocation stops new resolution and invalidates live capabilities where supported; terminate or reconnect affected sessions according to approved policy.
7. Deletion requires dependency/retention/key-recovery review. Tombstone metadata until references and recovery obligations are resolved; purge mechanics are proposed.

Provider outage, unavailable audit guarantees, unknown version or unsupported capability denies new secret access. Do not fall back to environment secrets, a broader provider identity or cached expired material. Provider recovery/backup, encryption key custody, offline availability and breach response require validated operator runbooks. Managed encrypted local store, enterprise vault integration and OS-protected keystore are candidates; none is silently selected.

## Disclosure and redaction

No secret values in portable definitions/packages, tools, pipelines, conversations, results, logs, audit metadata or errors. Reference IDs may themselves be sensitive and need read authorization. Driver DSN/error normalization strips credential fields; canary tests cover nested options, exception chains and correlation logs. Plugins get capability broker access only. Audit records include reference/version/purpose/outcome under permitted metadata, never resolved material.

- **FR-SECRET-001:** Resolve secret access only through scope/purpose/audience/expiry and independently authorized provider/broker operations.
- **AC-SECRET-001:** Cross-tenant/expired/revoked reference and provider/audit outage yield no usable handle or leaked bytes; rotation/recovery are demonstrated with synthetic material before real credentials.

See [schemas](../../schemas/platform/foundation.schema.json#/$defs/SecretReference), [safe fixture](../../examples/platform/SecretReference.json), [security](../08-security/secret-management.md) and VAL-013 in the [register](../13-development/open-issues-and-validation.md).
