# FP-004 — reuse inventory and dependency authorization boundary

Status: reuse assessment completed; FP004-DEP-01 and FP004-SEC-01 explicitly
authorized by Owner answers during this execution; implementation and controlled
browser integration are in validation. No package Owner acceptance.
Baseline: main, HEAD `099b56a421fb09cc192366299a02b187d0eac159`,
tree `4219a140278078bc6d36c95256f84f5056296598`.
The 18 pre-existing untracked screenshots/local publication-review artifact are
unrelated, preserved and not proposed for FP-004 publication.

## Reuse and gaps (source inspection, not execution evidence)

| Area | Existing source | Reuse / integration gap |
|---|---|---|
| Identity/account | `packages/domain/src/eaag_domain/identity/__init__.py` | Principal, active/disabled lifecycle, Credential, Session, SecretText; exact canonical principal ID, not email; no HTTP implementation |
| Real authentication | `packages/application/src/eaag_application/identity/service.py` | LocalIdentityService login, dummy verifier for unknown accounts, global/account/origin admission, version recheck and atomic session issuance; must not replace with fake success |
| Passwords/tokens | `packages/identity-adapters/src/eaag_identity_adapters/security.py` | Argon2id m=19456 KiB/t=2/p=1, bounded verification/concurrency, rehash; 256-bit opaque bearer, stored digest; required Argon2 dependency absent from FP-002 environment |
| Session lifecycle | LocalIdentityService.validate/logout/disable/change_password | Absolute 1 hour / idle 15 minutes; recheck account and credential version; no JWT, refresh-token or browser transport; clock is an explicit port |
| Bootstrap | LocalIdentityService.arm/bootstrap; `packages/application/src/eaag_application/coordination/service.py` ActualInitialGrant | One-time expiring capability, closed installation state and actual Governance participant; SyntheticSecurity/SyntheticAdministratorGrant are test-only and cannot be relabelled as real governance/audit |
| Persistence | `packages/persistence/src/eaag_persistence/identity.py`, `bootstrap.py`, `platform_grant.py` | Existing PostgreSQL adapters require separately authorized database/profile; no database access or migration authorized here; no existing complete in-memory IdentityStore found in reviewed identity modules |
| Identity context | `packages/application/src/eaag_application/identity/session_ports.py`; context-owned resolver | SessionInput/SessionFacts ports bind opaque input; browser headers are not identity/membership authority |
| Policy | Canonical `/api/v1/auth/me` has `identity.read-self` authorization in `packages/contracts/openapi/platform-foundation.yaml` | Must preserve this contract, not introduce duplicate weaker me route; platform self-access composition needs explicit policy integration |
| Audit | `packages/application/src/eaag_application/audit/service.py`, `ports.py`; domain AuditEvent | Canonical authentication event exists; Identity AuthenticationAudit staging currently has test-intent interface; canonical attribution/correlation and atomic intent bridge remain integration work |
| Runtime | `apps/control-plane/src/eaag_control_plane/runtime.py`, `http.py` | Retain loopback Host, bodyless health, lifecycle, timeouts, admission and sanitized X-Request-ID responses; login requires narrow route-specific body allowance |
| Browser | Accepted FP-003 shell/shared-ui/Studio and exact health proxy | No Login/session transport or session state; preserve all 27 components, tokens, OS reduced motion and product/Studio separation |

These are actual source findings, not claims that PostgreSQL, Policy or Audit
integration has run. The dedicated FP-004 specification does not exist in this
baseline. Cookie transport, CSRF, policy/audit bridging and controlled persistence
remain work to specify and validate after the authorization decision below; no
material trust change is accepted by this note. FP-005/006/007 remain out of scope.

## FP004-DEP-01 — proposed reuse of existing Argon2 implementation

Disposition: **OWNER_AUTHORIZED** by the explicit answer “مجوز محدود نصب
(Recommended)” to the scoped dependency question in this FP-004 execution.

The approved FP-002 environment contains FastAPI 0.168.0 and Uvicorn 0.57.0 but
has no argon2-cffi, SQLAlchemy or Psycopg. This was checked using only
importlib discovery/package metadata in `.venv-fp002`; no private environment,
database configuration, credentials or fixtures were inspected.
`tooling/requirements-fp002.lock` has no Argon2 entry.

The existing candidate `tooling/requirements-slice-03.lock` records:

- argon2-cffi 25.1.0;
- argon2-cffi-bindings 25.1.0;
- cffi 1.17.1;
- pycparser 2.22.

These identify the existing implementation graph, **not** a fresh compatibility,
license, provenance or advisory approval for FP-004. Do not install the whole
historical lock or import its SQL/database/test tooling.

Requested bounded decision: authorize official-source review, exact hash-pinned
acquisition and installation of only the existing Argon2 graph necessary for the
accepted adapter into `.venv-fp002`, after Python 3.12/Windows x64, license,
integrity and current advisory checks. If those exact historical versions fail
review, stop for the exact necessary version change; do not silently substitute.
Record a dedicated reproducible FP-004 lock without changing FP-002's historical
lock/evidence. No alternate password hashing algorithm or parameter change,
protected environment reuse, PostgreSQL, Docker or migrations are included.

The four official PyPI Windows/Python-compatible wheels were reviewed, their
embedded license notices inspected (MIT / BSD-3-Clause), and SHA-256 verified
against versioned official PyPI metadata. Version-specific PyPI vulnerability
metadata reported no entries; direct OSV query returned HTTP 403, not a passed
OSV check. The exact four versions were installed offline with `--require-hashes`
in `.venv-fp002`; `pip check` reported no broken requirements. The additive
`tooling/requirements-fp004-identity.lock` pins the selected wheels; no historical
lock changed. No password fallback or alternate cryptography was introduced.

## FP004-SEC-01 — Owner-approved bounded composition decision

Disposition: **OWNER_APPROVED** by the explicit answer “تأیید گسترش محدود
(Recommended)” to the scoped security composition question. The discovery and
proposal rationale below is retained; only the narrow controlled principal-self
and process-local transaction profile is authorized, not general platform policy.

Source inspection established a narrower accepted boundary than the requested
browser experience:

- The canonical me route declares `identity.read-self`, but `PERMISSIONS` has no
  such action (`eaag_domain/governance/__init__.py`).
- `eaag_domain.policy.action_permission` rejects scopes outside organization and
  workspace. `PolicyContext` is ResolvedTenantContext or IsolatedSecretSubject,
  not a principal-only self context. `ReferenceEvaluator` returns unsupported-action
  rather than Allow for an unknown action. Creating a synthetic tenant or skipping
  this evaluator to return me would violate the requested current-policy boundary.
- `ActionDeclaration` explicitly forbids production activation; its
  `isolated_evaluable` property excludes platform scope. These restrictions must not
  be removed globally for the Login integration.
- ActualInitialGrant requires the Governance-owned PlatformGrantStaging participant.
  The existing AtomicBootstrapStore provides it via the shared PostgreSQL
  transaction. ADR-060's accepted direction is explicitly limited to that local
  PostgreSQL transaction, not a certified process-local replacement.
- Identity's existing audit stage API is an internal test intent; rebranding
  SyntheticSecurity as the required canonical Audit integration would be a bypass.

Proposed bounded disposition: approve an **additive controlled-only principal-self
policy context/action** in the existing Policy engine, permitting only the current
validated principal's `identity.read-self` (never tenant/platform-management
authority), and an explicit **process-local transaction profile** implementing
the existing Identity/Governance/Audit ports with atomic rollback, canonical audit
events and no persistence/restart/production claim. The bootstrap grant must be
the existing fixed Governance-owned initial binding, not an unrestricted new
administrator or success flag. Required policy/audit failure must deny.

Existing tenant-policy restrictions and PostgreSQL coordination remain unchanged;
all new entry/effect paths require negative tests. No general platform policy,
FP-005/006/007, durable production audit, database access or Gate A closure is
included. Alternatively, keep the current accepted composition boundary unchanged
and report FP-004 blocked pending a separately authorized persistent integration.
Do not silently treat an isolated substitute as already accepted security semantics.
