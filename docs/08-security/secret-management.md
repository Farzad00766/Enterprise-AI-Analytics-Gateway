# Secret Management

Status: draft engineering specification; no production implementation exists.

## Brokered credentials

Store only secret references in definitions. Authorize secret resolution by tenant, capability, destination and worker audience; issue short-lived scoped handles where supported. Rotate/revoke credentials, audit resolution without values and redact driver DSNs. Secret backend is unresolved; environment examples are not a production vault design. Plugins never receive unrestricted source credentials.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Scan exports/logs/jobs/errors for seeded canary credentials; test revoked references and cross-tenant handle reuse.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

Reference/handle, rotation/revocation/expiry/audit/outage contracts are provider-independent; real credentials remain blocked by VAL-013. See [authoritative details](../06-contracts/secret-management.md).
