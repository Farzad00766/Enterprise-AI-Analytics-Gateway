# FP-005 — Authoritative acceptance criteria register

Status: **EAAG-FP-005_IN_PROGRESS**. Gate A BLOCKED; Production DISABLED;
FP-006 NOT_STARTED.

Historical note: an earlier checkpoint recorded that the original Section 27
text was unavailable and used placeholders. That record is preserved as history
and superseded by the complete authoritative text supplied by the Product Owner
below. Requirements are kept separate from execution evidence in
`docs/fp005-validation-results.json`.

| ID | Authoritative requirement |
|---|---|
| A01 | Published FP-004 baseline verified. |
| A02 | Existing organization/workspace infrastructure assessed and reused without unnecessary duplication. |
| A03 | Authorized organization creation succeeds. |
| A04 | Unauthorized organization creation is denied. |
| A05 | Organization identity is unique and immutable. |
| A06 | Canonical name, slug and uniqueness rules enforced. |
| A07 | Organization listing, search, counts and pagination are restricted to authorized data. |
| A08 | Unauthorized organization access denied without unintended enumeration disclosure. |
| A09 | Authorized organization update succeeds. |
| A10 | Unauthorized organization update denied. |
| A11 | Organization suspension is Policy-authorized and audited. |
| A12 | Authorized organization reactivation succeeds. |
| A13 | Ordinary workspace operations under a suspended organization are denied. |
| A14 | Authorized workspace creation succeeds. |
| A15 | Workspace creation without valid owning organization is denied. |
| A16 | Workspace creation in unauthorized organization is denied. |
| A17 | Workspace has exactly one owning organization. |
| A18 | Workspace ownership mutation is denied through API, Application and Persistence boundaries. |
| A19 | Workspace listing, search, counts and pagination are limited to authorized workspaces. |
| A20 | Cross-organization workspace access is denied. |
| A21 | Unauthorized cross-workspace access is denied. |
| A22 | Authorized workspace update succeeds. |
| A23 | Unauthorized workspace update is denied. |
| A24 | Workspace suspension and reactivation obey independent stored state and effective organization state. |
| A25 | Organization and Default Workspace creation are atomic and duplicate-safe, including failure and concurrency scenarios. |
| A26 | Context derives from authoritative authenticated principal and session state. |
| A27 | Invalid organization selector denied. |
| A28 | Invalid workspace selector denied. |
| A29 | Mismatched organization/workspace ownership denied. |
| A30 | Missing scope does not imply privilege escalation or implicit Platform context. |
| A31 | Caller-supplied identity, role, membership or permission assertions are not trusted. |
| A32 | Authorization, lifecycle and context are revalidated; stale authority is not accepted. |
| A33 | Revoked, expired or disabled-account session access is denied. |
| A34 | Organization membership does not implicitly grant all workspace access. |
| A35 | All mutations are Policy-authorized and subject to mandatory canonical Audit. |
| A36 | Mandatory Audit failure causes business rollback, including organization/default-workspace creation. |
| A37 | Audit does not disclose credentials, secrets, session tokens or sensitive configuration. |
| A38 | Audit capacity assessed and fail-closed exhaustion behavior demonstrated. |
| A39 | Shared application contracts and persistence ports used by both profiles. |
| A40 | Applicable cross-profile application and security semantics are consistent. |
| A41 | Actual PostgreSQL isolation, tenant constraints, restricted capabilities and direct access denial verified. |
| A42 | Wrong PostgreSQL target or dependency failure does not cause Memory fallback. |
| A43 | Concurrent operations preserve revision, uniqueness, lifecycle and ownership invariants. |
| A44 | Actual application and PostgreSQL restart preserve organization, workspace and Audit state. |
| A45 | Memory profile preserves its documented nonpersistent restart behavior. |
| A46 | OpenAPI matches real HTTP behavior and accepted HTTP security boundaries remain effective. |
| A47 | Frontend management features use real Backend APIs without operational Mock Data fallback. |
| A48 | Frontend protection and action visibility complement real Backend authorization. |
| A49 | Context selector exposes authorized contexts only and prevents cross-context stale state/cache disclosure. |
| A50 | Required loading, empty, forbidden, conflict, suspended and unavailable states are implemented. |
| A51 | English, Persian, LTR, RTL, themes, responsive layout and accessibility remain supported. |
| A52 | Applicable FP-004 and affected regression tests pass. |
| A53 | Architecture boundary checks pass without new violations. |
| A54 | Documentation, OpenAPI, JSON Schema and Foundation validation pass. |
| A55 | Accepted baseline protection remains valid. Gate A remains BLOCKED. Production remains DISABLED. FP-006 remains NOT_STARTED. |
