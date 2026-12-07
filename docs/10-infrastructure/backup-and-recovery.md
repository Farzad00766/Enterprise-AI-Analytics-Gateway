# Backup And Recovery

Status: draft engineering specification; no production implementation exists.

## Recovery scope

Back up authoritative PostgreSQL state/revisions, artifact manifests and stored analytical data where retained, secret-provider recovery material, encryption keys, identity/deployment configuration and audit evidence under separate controls. Cache can be regenerated; losing a cache must not lose authoritative definitions.

Approve RPO/RTO, retention and jurisdiction with operators. Perform isolated restore, verify referential/revision integrity, secret re-binding and audit continuity, then rerun tenant-denial and P0 analytical scenarios. Database backup alone cannot restore encrypted artifacts without keys. No recovery objective is claimed until tested.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

Backups include organization/workspace settings, definitions/revisions, policies, provider secret material and encryption/signing keys under separate custody, managed datasets/artifacts, audit evidence and extension config. Establish consistent metadata/artifact manifests, encrypted backups with authorized per-tenant access/integrity and key recovery. Restore trust/key material into an isolated environment, then compatible PostgreSQL/schema/configuration/policy/identity, secret bindings, artifacts and audit integrity; verify authorization before reconnecting sources/consumers. Customer-specific RPO/RTO and retention remain unapproved. Exercise corruption, missing key, incompatible schema, tenant-only restore and interrupted backup; no recoverability claim until an actual rehearsal. See [PoC plan](technical-validation-plan.md) and VAL-014.
