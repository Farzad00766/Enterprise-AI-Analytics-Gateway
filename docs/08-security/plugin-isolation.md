# Plugin Isolation

Status: draft engineering specification; no production implementation exists.

## Executable extension confinement

Manifests declare requested capabilities but enforcement belongs to a sandbox and broker. Default deny network/filesystem/process creation; cap CPU/memory/time, restrict mounts and drop privileges. Broker source operations and secrets, verify integrity/signatures/compatibility, quarantine failures. Candidate process/container/WASM boundaries require threat-driven PoCs; Python imports alone are not a sandbox.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Attempt host filesystem, credential, network, child-process and cross-tenant access from a malicious fixture; deny by enforcement rather than manifest claims.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
