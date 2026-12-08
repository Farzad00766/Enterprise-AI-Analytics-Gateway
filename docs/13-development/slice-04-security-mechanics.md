# Slice 04 candidate mechanics — Proposed, isolated only

P1-007 owns independently versioned Organization/Workspace memberships; Governance owns
P1-008 permission/role/assignment definitions. Canonical statuses are active/revoked.
Role has NO status, reserved-role marker or expiration in the schema: do not invent them.
Membership restoration, role disablement and resource-scope resolution remain unsupported.
Use exact scope equality; no organization-to-workspace inheritance or wildcard permissions.

Only canonical permission/action vocabulary used by the implemented operations is registered.
Holding a permission is not delegation. A separate exact actor/action/scope/permission-set
synthetic approval is required; missing decisions/unsupported obligations deny.
Candidate resolution is not final Allow, has no cache and evaluates current facts/versions.

Organization administrative coverage is a configured synthetic required-permission set,
not an administrator boolean or universal built-in role. A managed organization is enrolled
only after actual active assignments cover that set. All membership/role/assignment changes
in that organization acquire an organization-specific transaction advisory lock; no global
Slice 03 lock is reused. Lock timeout bounds contention, no automatic retry. Governance
and Membership own separate repositories behind explicit ports in a coordinated transaction.
Principal/organization/workspace eligibility is obtained through owning read facades, never
foreign table traversal. Foreign state can change after those reads: cross-context principal
disablement and organization lifecycle mutation remain blocked for managed subjects pending
a coordinated transaction/lock contract. No complete cross-context administrator guarantee.

Bootstrap-to-real-platform-role atomic coordination is NOT currently supported by the
Identity transaction port. Keep synthetic grant support and production bootstrap disabled;
define coordination dependency rather than sequentially committing a Governance grant.
Platform role representation can be domain-tested; tenant runtime cannot create platform roles.
No new dependency, Policy Engine, Membership group management or protected endpoint.
