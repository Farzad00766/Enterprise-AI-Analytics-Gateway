# Slice 07.1 owner decisions

These approvals apply to Slice 07.1 and extend the [original decision register](slice-07-secret-decisions.md). The published Audit acceptance and the Slice 07 history remain evidence of their original scope.

| Approval | Prior decisions | Authorized implementation |
|---|---|---|
| SEC-OWNER-01 | SEC-D01, D02, D05, D06, D10 | Governed `resource.read` for the requester's read-only destination and an independent `secret.use` evaluation for the enrolled workload. Policy input pins scope, binding and resource revision. Fixture grants only. Both decisions must pass typed enforcement. |
| SEC-OWNER-02 | SEC-D04, D06, D15 | Separate, in-process workload enrollment and proof validation with expiry, revocation and an exact lifetime/revision binding. Human session resolution remains unchanged. |
| SEC-OWNER-03 | SEC-D07–09, D12–14 | Keep the process-local verifier and single-use state. Durable intent occurs outside the lifecycle lock, with a second synchronized comparison before consumption. No persistent handle state. |
| SEC-OWNER-04 | SEC-D03, D09, D11, D13, D15 | Use existing Audit capabilities for confirmed intent before provider use. Preserve workspace and both actors. Do not equate an append with delivery, or acquire a dispatch credential. |
| QF-07-001 | SEC-D15 | Compare equivalent repository-wide tooling against the committed tree. Fix candidate regressions and preserve historical sources and migration bytes. |

## Source reconciliation

| Existing component | Required work | Security test |
|---|---|---|
| `SecretReference`, `SecretBinding` and fixed broker enrollment | Add an authoritative target kind and owned registry lookup; keep reference and target revision exact | Substitute resource, version, workspace and target kind |
| `SecretAuthorization` and fixture scripted permits | Run the actual PolicyService twice, with separate requester and workload evidence and PEP enforcement | Allow only when both independent decisions permit; deny with missing facts, obligations, or explicit denies |
| `ContextResolver` and static workload object | Continue resolving human facts through the existing resolver; enroll and validate a distinct runtime principal | Deny human or foreign proof, stale revision, revocation and restart |
| Process-local verifier and state lock | Release lock for Audit writes, then compare the same active record and sample the clock after acquiring it | One consumer, revoke race, expiry during admission and uncertain commit |
| `AuditService`, `PostgresAuditStore`, Audit v1alpha1 | Reuse immutable append and confirm contract. Keep positive durable dual-actor effects disabled until attribution is representable | Fail-closed Audit admission, canonical event coverage, and candidate org-only integration tests |

## Newly identified Audit contract conflicts

Audit v1alpha1 has one authenticated `principal`. Its execution and decision identifiers are correlation fields, with no second actor semantics. Two events are possible with current shapes, but a contract is needed to designate each actor's role, bind the pair and establish what counts as admission if one write fails. A future typed actor-pair event is the recommended alternative. No actor is substituted and no metadata field is repurposed as an actor.

The [PostgreSQL append adapter](../../packages/persistence/src/eaag_persistence/audit.py) rejects any event scope other than its exact organization before executing SQL. The [applied append function](../../infrastructure/database/migrations/versions/s06_001_audit.sql) rejects workspace writes even though the row shape includes a workspace ID. The persisted reconstruction currently constructs organization ownership without a workspace ID. Workspace attribution requires an owned, authoritative membership/ownership projection and reviewed append, read/reconstruction and dispatch behavior. A no-migration path can validate the existing organization capabilities in isolation, but cannot admit workspace effects. Downgrading a workspace event to organization scope would lose authoritative attribution.

The accepted integrity latch restricts delivery. Its existence does not establish an append or protected-operation policy. Define that policy alongside the Audit attribution decision. Until then the durable secret-effect adapter fails closed. For handle revocation the existing broker requires Audit intent and reports failure when confirmation is unavailable. Revoking independent workload authority still prevents new validation without modifying a handle. A production emergency revocation policy during Audit outage remains to be reviewed.
