# FP-004 — Identity & Session controlled vertical feature

Current: **EAAG-FP-004_DUAL_PROFILE_IDENTITY_SESSION_ENGINEERING_ACCEPTED**,
**PENDING_OWNER_PUBLICATION**; [formal Owner record](fp-004-owner-engineering-acceptance.md).
Requirement traceability FP004-F01–F12 and final A01–A45 remain in this specification
and the linked closure; no scope or functional contract changed by registration.

Current: **EAAG-FP-004_IMPLEMENTED_PENDING_OWNER_ACCEPTANCE**.
[Final requirements/security matrix](fp-004-engineering-closure.md),
[startup](fp-004-owner-startup.md). The earlier status paragraphs below are
historical implementation checkpoints superseded by final SQL execution.

Latest status and actual dual-profile execution:
[PostgreSQL implemented and exercised](fp-004-postgresql-executed.md).
Earlier blocked checkpoint text below is retained as historical progression,
not the current PostgreSQL execution disposition.

Status: Memory implemented; FP004-D01 PostgreSQL composition BLOCKED by material
security/adapter mismatches, not merely pending database execution.
[Latest implemented account-port/parity corrections and execution results](fp-004-integrated-engineering-progress.md).
[Dual-profile assessment](fp-004-dual-profile-assessment.md) and
[blocked Owner handoff](fp-004-postgresql-owner-handoff.md).
No Owner acceptance. Gate A BLOCKED;
Production DISABLED. Baseline main `099b56a421fb09cc192366299a02b187d0eac159`,
tree `4219a140278078bc6d36c95256f84f5056296598`.

> **Brand (BRAND-001):** user-facing product name is **ORACLE NEXUS** (short
> **NEXUS**) via `packages/shared-ui/src/brand.ts` and the shared Brand component.
> Technical identifiers (`eaag_controlled_session` cookie, `X-EAAG-CSRF` header,
> `eaag_*` namespaces, storage keys) are unchanged.

## Authority, ownership and decisions

The current Owner task authorizes FP-004 only, under RD-P03/P07/P08/P09.
Identity Management owns Principal/Credential/Session and LocalIdentityService.
Governance owns the closed principal-self policy and fixed initial platform grant.
Audit owns canonical AuditEvent, AuditService and the reused MemoryAuditStore
controlled partition. Web Console owns presentation, not security invariants.
Trace FR-IDENT-001/002/003, FR-BOOTSTRAP-001, AC-IDENT-001/002/003 and P1-006/013/016.
[Reuse/decision assessment](fp-004-identity-integration-assessment.md).

Owner explicitly approved FP004-DEP-01 (existing four-package Argon2 graph only)
and FP004-SEC-01 (additive principal-self policy and process-local atomic
Identity/Governance/Audit composition). These are controlled-only mechanics, not
an expansion of ADR-060's accepted PostgreSQL evidence or general platform policy.
ADR-020's single policy authority, ADR-029/030 dependency direction and all existing
tenant restrictions remain in force. No global validation issue is closed.

## Implemented composition

New explicit entrypoint `eaag_control_plane.identity_runtime` composes the accepted
FP-002 health application unchanged and identity routes under an outer shared
admission bound. Original runtime/health behavior is preserved; `http.py` title
and `__main__.py` argparse description have branding-only changes.
Identity is an explicit managed dependency; unavailable audit/closed identity
makes readiness false while liveness retains FP-002 semantics. Startup exceptions
never fall back to a permissive profile.

ControlledStore implements the actual IdentityTransaction protocol with serialized
copy-on-write transactions, real account/verifier/session records and atomic
rollback. It is not a canned user/session response dictionary. LocalIdentityService
remains the only password/session/bootstrap state machine. A single mandatory
canonical audit append precedes synchronous state publication under the same lock;
failure publishes no identity/grant/session changes. AuditService and MemoryAuditStore
are reused without external delivery. This is process-local consistency only, not
disk durability, restart persistence or PostgreSQL integration. Capacity saturation
fails closed; restart creates a fresh empty controlled installation and requires
explicit operator bootstrap again, never automatic rearming of an existing store.

The fixed Governance participant creates `candidate-initial-platform` binding
with only the existing `organization.create` permission; no organization-create
route or arbitrary administrator API is exposed. Authentication grants no tenant
membership/context. Principal-self is a separate closed context with only
`identity.read-self`, same authenticated subject and target, active credential/session
validation and fixed controlled mode. Existing tenant evaluator rules are unchanged.

## Bootstrap and credentials

Run `scripts/fp004-runtime.ps1 -Bootstrap` in a local interactive operator terminal.
The operator supplies exact lowercase PrincipalId, synthetic display name and
twice-entered `getpass` input. Password is not a CLI argument or printed.
The existing ten-minute one-time arm/bootstrap capability and ActualInitialGrant
participant are used. Missing operator capability, duplicate initialized store,
replay, expired proof and unavailable audit deny. No public registration, bootstrap
HTTP route, default password, external SSO, recovery or account administration.
The supplied offline blocklist is explicitly synthetic, not a production breached
password corpus. Hash parameters and 15-character/1024-byte policy are unchanged.

## HTTP/browser security

Runnable controlled profile contract:
`packages/contracts/openapi/controlled-identity.yaml`. It is a profile-specific
transport binding, not a second Identity service or duplicate me implementation.
Canonical `/api/v1/auth/me` returns the existing Principal shape; no redundant
session/account operation or bearer response body is added.

| Route | Request / success | Denials |
|---|---|---|
| POST `/api/v1/auth/login` | Exact JSON principalId/password; Principal + cookie | Generic 401 for incorrect/unknown/disabled/throttled account; malformed 400, type 415, size 413, dependencies 503 |
| GET `/api/v1/auth/me` | Bodyless, no selectors; current validated Principal | 401 invalid/expired/revoked/disabled; no browser-supplied identity/tenant authority |
| POST `/api/v1/auth/logout` | Bodyless; server revocation, `loggedOut: true`, cookie deletion | 401 unknown credential; repeated retained revoked credential is idempotent; outage is not success |

All responses use no-store, server-generated UUIDv4 X-Request-ID and sanitized
FP-002-style error envelope. Canonical Audit IDs prefix the same UUID with `req-`
to satisfy the existing identifier grammar; correlation is preserved, not reflected.
Only login permits body bytes (4096 maximum; password 1024 UTF-8 bytes), strict
JSON with duplicate/unknown fields rejected. Unapproved routes, methods, normalized/
encoded paths and query parameters deny. Shared application limit 16, five-second
deadline, hash adapter's two CPU slots, Uvicorn backstop and h11 bounds are preserved.

Cookie `eaag_controlled_session`: HttpOnly, SameSite=Strict, host-only, Path
`/api/v1/auth`, Max-Age=3600; deletion uses the same path/attributes. Tokens never
enter JSON/browser storage. Login always issues a fresh session and revokes a
previous presented valid session. Absolute one-hour and rolling 15-minute idle
expiry are enforced by the existing server service, not a browser timer.

**Explicit local HTTP exception:** Secure is omitted only in this numeric-loopback
controlled profile; the entrypoint rejects production and non-127.0.0.1:8765.
No production cookie profile is enabled or claimed validated. POST requires exact
Origin (`http://127.0.0.1:5173` or backend `http://127.0.0.1:8765`) and custom
X-EAAG-CSRF=1, with no Referer/forwarded-header fallback. Cross-site Fetch Metadata
denies. CORS is not enabled. Spoofed identity/role/tenant/forwarding authority denies.

Vite's explicit allowlist adds only these path/method pairs and forwards necessary
cookie/origin/CSRF headers and Set-Cookie without rewriting security attributes.
Health remains public/bodyless, strips cookies and keeps its sanitized 502 without
invented IDs. No production proxy configuration is introduced.

## Browser experience and reuse

Login uses existing SpotlightCard, StatefulButton, BlurFade, DotPattern,
ThemeToggler, Button and functional controls; account menu reuses the existing
Radix dropdown primitive. No new visual framework, frontend dependency or upstream
snapshot change. The authenticated shell retains AnimatedSidebar and System Health.
Persian/English, RTL, light/dark and OS reduced motion remain shared conventions.
No fake dashboard, organization, role, registration/reset or SSO controls.

SessionProvider restores only via me, blocks protected content while unresolved,
aborts obsolete requests and uses a sequence guard against late state restoration.
Logout clears identity-bound views immediately and calls the server; failure becomes
uncertain, not confirmed logout. Non-sensitive UI preferences survive. Focus,
visibility and bounded one-minute rechecks validate server state without using
cached account data as proof. Health endpoints remain unauthenticated.
Safe post-login navigation is the fixed internal `/system-health` path.
Studio stays separately development-only and is not required for product login.

## Requirements traceability and validation intent

| ID | Requirement | Implementation | Required evidence |
|---|---|---|---|
| FP004-F01 | Controlled Identity Bootstrap | operator_channel, arm/bootstrap, fixed grant | uniqueness/replay/audit rollback; interactive handoff |
| FP004-F02 | User Authentication | unchanged LocalIdentityService + Argon2Passwords | real correct/wrong/unknown/disabled/throttled tests |
| FP004-F03 | Secure Session Issuance | existing random token/digest/version binding + cookie | unique sessions, fixation rotation, no token body |
| FP004-F04 | Browser Session Restoration | SessionProvider + me | browser refresh and mocked race tests distinguished |
| FP004-F05 | Server-side Session Validation | validate + locked current/self policy | unauthenticated/forged/foreign denial |
| FP004-F06 | Expiration and Revocation | existing Clock/Session.require_live/disable | exact idle/absolute and lifecycle rejection |
| FP004-F07 | Secure Logout | logout + correct cookie deletion | old credential denied; unavailable is uncertain |
| FP004-F08 | Current Account Information | principal_to_contract | no hashes/credential/other-principal fields |
| FP004-F09 | Protected Route Access | ProtectedRoute plus server current policy | no pre-initialization render; fixed internal redirect |
| FP004-F10 | Authentication and Session Audit | canonical AuditService/MemoryAuditStore participant | ordering, secret exclusion, atomic rollback |
| FP004-F11 | Login and Account Experience | identity feature + shared-ui | locales/themes/responsive/keyboard/browser captures |
| FP004-F12 | Existing Security Integration | explicit controlled host/proxy/policy | original FP-002 tests, FP-003 tests, boundary/deny checks |

Final executed results, coverage gaps and publication evidence must be reported
separately; this specification alone is not a passing acceptance result.
