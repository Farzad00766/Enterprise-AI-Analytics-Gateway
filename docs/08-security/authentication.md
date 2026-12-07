# Authentication

Status: draft engineering specification; no production implementation exists.

## Identity assurance

Provide platform-owned authentication capabilities with enterprise OIDC/SSO and service identity ports. Validate issuer/audience/signature/expiry, use PKCE/state/nonce where appropriate, rotate signing keys and reject identity headers from untrusted proxies. Local login/password/session implementation and bootstrap recovery require explicit review; never ship a default administrator password.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Test expired/wrong-audience tokens, issuer substitution, replay, logout/revocation and offline identity operation with approved configuration.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

Local first-admin/bootstrap/login/recovery and OIDC claim mapping are specified; no default/permanent bootstrap credentials. VAL-016 remains open. See [authoritative details](local-identity-bootstrap.md).
