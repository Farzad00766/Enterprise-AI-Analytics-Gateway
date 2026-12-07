# Air Gapped Deployment

Status: draft engineering specification; no production implementation exists.

## Offline artifact chain

Produce an approved inventory of wheels, npm packages, images, database drivers/client libraries, browser binaries, notices, SBOMs and signatures/digests. Use a staged internal registry/media transfer with provenance and malware checks; build/install against offline mirrors. Optional LLMs must be local/approved or disabled.

Disable required telemetry, update, licensing and model-download calls. Test DNS/network-denied installation, startup, upgrades, analytics, backup/restore and dependency scanning updates. Rehearsal and licensing review are required before claiming air-gap support; no such validation has happened yet.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

Offline install/upgrade/rollback bundles must contain locked hashed wheels/npm packages, database clients/drivers, container images/base layers, browser binaries, signed extensions, SBOM/notices and migration/configuration inventory. Validate signing trust locally before import; never fetch at install/start. Use local identity/secret provider and optional local model endpoint; no external activation or telemetry dependency. Rehearse all operations with all external egress/DNS blocked and verify rollback/key recovery/extension integrity. VAL-012 remains open; see [POC-18](technical-validation-plan.md).
