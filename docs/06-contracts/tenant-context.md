# Tenant Context and delegated authority

Status: internal runtime contract, not a public client-controlled request model.

## Identity distinctions

AuthenticatedIdentity is a verified principal plus authentication evidence. Active organization/workspace selects a requested working scope, validated against authoritative ownership/membership. Effective authorization context references current membership/role/policy/attribute versions; it is not a permanent permission snapshot. Delegated identity preserves the original requester with bounded actions, audience and expiry. Runtime service identity authenticates the executing workload but does not inherit unrestricted requester/tenant authority.

The [TenantContext definition](../../schemas/platform/foundation.schema.json#/$defs/TenantContext) contains principal, organizationId, optional workspaceId, AuthenticationContext, requestId, correlationId, optional DelegationContext and authorizationContextReference. Workspace-scoped actions require workspace context even though organization-level actions may omit it. JSON Schema proves shape only; the resolver checks membership, organization/workspace relationship, active state and resource ownership. Clients may propose scope selectors and correlation hints, never trusted context objects, role lists, branch attributes or decision permits.

Platform-only management, such as organization creation, uses the separate [PlatformContext](../../schemas/platform/foundation.schema.json#/$defs/PlatformContext) with explicit `scopeType: platform` and no organization/workspace identifiers. It is not a TenantContext with missing scope. PDP requests accept this explicit variant only for PlatformResourceOwnership and require verified platform authority; tenant resources still require TenantContext and organization membership. The internal request property's historical name `tenantContext` carries this closed context union, never an arbitrary unscoped object. Secret access for platform signing material may use the explicit platform variant; it cannot authorize enterprise source access without validated tenant scope.

## Trusted construction and propagation

| Boundary | Construction and verification | Re-evaluation |
|---|---|---|
| HTTP / REST | Verify session/token, map local principal, validate route/body selectors against authoritative resources | Each protected operation and page |
| MCP | Authenticate consumer, bind logical endpoint scope, preserve delegated subject if used | Discovery and each tool invocation, then execution/output |
| Background jobs | Persist requester/scope, target revision and expiry, authenticate worker separately | Claim/dispatch and before each protected effect; no stale role list |
| Query / pipeline | Verify workload audience/capability plus requester context and dependency scope | Admission, dispatch, source access, materialization/cache and output delivery |
| Scheduler (P1) | Resolve schedule owner/service identity and one bounded occurrence | Every firing and retry; removed owner cannot keep running |
| Assistant | Resolve conversation/assistant scope and intersect tool restrictions with original user | Each context disclosure, provider send, tool call and result delivery |
| Extension runtime | Issue capability-specific broker handle; no raw tenant assertion grants source rights | Every broker operation and returned artifact |
| Event publishing | Resolve monitor/source and authorized recipient/destination separately | Publish and each retry/delivery; revoked recipient denies |

Admission validates authoritative membership/credential status; dispatch refreshes current policy and attributes. Long-running work uses bounded decision/capability leases and checks cancellation/revocation before protected stages and output. Exact lease duration and revocation latency need VAL-006/009 tests; no approved numeric grace period is assumed. Authorization cache keys include scope, original principal, action, resource/revisions, trusted attribute versions and policy epoch. Expired/unknown versions deny rather than reuse an old Allow.

## Failure behavior

Missing tenant context on a tenant operation denies; a runtime identity cannot fabricate it. Invalid organization/workspace membership, resource organization mismatch, expired delegation, revoked credential and unavailable authoritative attributes all stop admission/claim/effect. Already computed bytes remain inaccessible on revoked delivery permission. Retry cannot substitute a more privileged service identity. Cancellation/revocation clears scoped handles and follows artifact retention/cleanup, not a default shared cache.

## Examples and acceptance

Positive and malformed examples are under [platform fixtures](../../examples/platform/TenantContext.json) and [negative fixture](../../examples/platform/invalid-TenantContext.json). Structurally valid cross-tenant references are semantic negative cases, not schema errors.

- **FR-CONTEXT-001:** Construct tenant context only from verified identity and validated relationships and propagate original requester separately from workload identity.
- **AC-CONTEXT-001:** A job submitted before role revocation but claimed afterward is denied; no old snapshot or trusted worker identity restores authority.
- **AC-CONTEXT-002:** Forged organization/workspace header, expired audience-bound delegation and foreign resource ID each produce a sanitized audited denial with no protected read/write.

See [secure plane communication](../08-security/plane-communication.md) and [readiness gates](../13-development/readiness-gates.md).
