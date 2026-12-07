# Local Identity and Administrator Bootstrap

Status: detailed proposed security implementation specification; VAL-016 is not resolved.

## State and first administrator

New installations start uninitialized, with all protected APIs denied. An operator explicitly arms bootstrap through an authenticated local installation channel restricted to the host administrator. Generate a cryptographically random one-time challenge; store only a verifier plus expiry and one-use state. Do not ship a default administrator, password, static token or automatic public first-user-admin route. A future remote setup channel requires separately approved transport/rate/replay controls; it is not implicitly enabled.

Atomically consume the challenge, create local principal/credential, assign the initial platform administrator and persist mandatory audit intent. A concurrent second attempt loses compare-and-swap and creates no account. Expired, replayed, missing or tampered challenge denies. Bootstrap closes permanently after success; rearming requires an explicit audited offline recovery procedure, not editing an environment variable or deleting an initialized flag. Challenge lifetime and storage/key choices require security review, not an invented production default.

## Credentials and sessions

Use a reviewed memory-hard password-hash implementation (Argon2id candidate; parameters calibrated and approved per deployment), unique random salt and explicit hash version/rehash strategy. Never implement custom cryptography or store recoverable plaintext. Password policy permits long passphrases, screens known-compromised choices using an offline-compatible source and avoids arbitrary composition rules without policy justification. Password length/hash cost and account lock/rate thresholds remain approved configuration, not hardcoded security claims.

Local login verifies hashes through a bounded authentication adapter. Rate-limit by account and request source while avoiding permanent denial-of-service lockout; use uniform errors/timing and audit failed attempts. Sessions/tokens have explicit issuer, audience, subject, session ID, issued/expiry and revocation state; protect signing keys in Secret Management. Rotate refresh material if adopted, revoke on disable/password recovery and reject reuse. Browser storage/cookie/CSRF choice requires threat-reviewed deployment-specific implementation; do not assume bearer tokens in localStorage are safe.

OIDC is optional: validate issuer/audience/signature, allowed algorithms, state/nonce/PKCE, expiry and key rotation; map `(issuer, subject)` to local principal. External claims do not create roles without explicit mapping. IdP outage never authenticates unknown users or upgrades existing sessions. Approved local emergency identities may operate offline with bounded authority, normal policy and audit; no required SaaS recovery/activation call.

## Recovery and service identities

Account recovery requires verified organization policy and one-time expiring proof with replay protection; no secret answers or unauthenticated email-to-admin conversion. Administrator recovery is an operator-controlled local procedure with identity verification, dual control where configured, audit and session/key revocation assessment. Emergency access is explicitly enabled, time-bounded, scoped and reviewed after use; never an undocumented backdoor bypassing policy/audit. Lost encryption/signing keys require recovery runbook and may invalidate sessions rather than fabricating continuity.

Service-account credentials are separately issued/revoked/rotated through authorized secret-provider channels; metadata APIs return only references. MCP/application principals never receive platform-admin identity by client registration. Runtime workload certificates/tokens authenticate services only and still require delegated requester authority.

## Security acceptance

- **FR-BOOTSTRAP-001:** Exactly one first-administrator transaction may consume an armed unexpired challenge, with durable audit intent and no default credentials.
- **AC-BOOTSTRAP-001:** Race two valid bootstrap requests, replay/expire/tamper challenges, try unarmed/public creation and remove audit storage; no unauthorized administrator/token results.
- **AC-BOOTSTRAP-002:** Test password/hash upgrade, brute-force limits, token/session revocation, key rotation, OIDC issuer/claim substitution, offline login and local emergency recovery before platform enablement.

Pure identity/domain code may be implemented behind fake ports. Successful login, real credential processing, bootstrap and recovery remain disabled until VAL-006/013/016/017 evidence is satisfied. See [identity contracts](../06-contracts/platform-foundation.md), [secret contract](../06-contracts/secret-management.md) and [readiness gates](../13-development/readiness-gates.md).
