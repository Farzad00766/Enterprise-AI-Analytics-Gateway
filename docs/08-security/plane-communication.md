# Secure Control Plane and Data Plane Communication

Status: proposed secure dispatch design; single initial data plane, no service mesh requirement.

## Service identity and delegated authority

Authenticate control API, dispatcher, query/analytics/background workers and extension broker separately. Workload identity proves a permitted process/host/environment, not user data access. Mutual authenticated TLS is a candidate for network boundaries; colocated authenticated IPC is a candidate only if equivalent peer identity/integrity/isolation is proven. Register permitted workloads and data-plane locality/capabilities through operator-controlled management. Reject unregistered worker or incompatible contract version.

Dispatch binds job/attempt ID, immutable revision closure, original principal and TenantContext, scope, permitted actions/sources, environment/locality, policy epoch, audience, issue/expiry, nonce/replay key, deadline, request digest and correlation. Use authenticated integrity-protected channels plus audience-restricted capabilities; exact token/signature format remains VAL-009. No raw secrets, bearer user credentials or forever-valid permit snapshots in queue bodies. Persist durable job state in PostgreSQL; queue delivery is only notification.

## Validation and lifecycle

Dispatcher verifies authoritative caller access, records durable audit intent and issues least-privilege delegated capability. Worker authenticates dispatcher, checks request integrity/audience/expiry/environment/tenant and claims a fresh attempt lease. It resolves current policy and scoped secret handles; replayed nonce/old attempt/foreign organization or environment rejects. During long work, re-evaluate before source, materialization and output effects and honor cancellation/revocation. Signed request alone does not remove current authorization checks.

Certificate/token lifecycle includes protected issuance, trust anchors, rotation overlap, expiry, revocation, key recovery and workload removal. Fail closed on unknown issuer, expired chain, wrong audience or untrusted registration. Network segmentation restricts worker access to needed broker/state/source/secret/artifact endpoints; extensions cannot call management authority or reuse a query worker credential. No unrestricted egress or implicit replication.

Result completion binds accepted job/attempt, digest, typed schema, quality and opaque artifacts. Reject stale lease/duplicate completion, enforce current result-recipient policy and locality, then expose authorized data/provenance. Control messages, metadata, logs and analytical results obey sovereignty just like raw source data. Capability/rotation/expiry durations await operator/security approval and test evidence.

## Required tests (not executed runtime tests)

Positive: registered local plane accepts a correct audience-bound, current, permitted tenant job; separately authenticated worker returns scoped result and original caller correlation.

Negative: wrong workload/issuer/certificate/audience; revoked/expired capability; message tampering/replay; duplicate/late attempt; cross-organization dispatch; unauthorized environment/data transfer; permission revoked after acceptance; foreign result recipient; worker credential used as end-user admin; certificate rotation/outage; denied egress. Each denies without secret/data disclosure and records sanitized audit. Distributed plane/mesh infrastructure remains P2; this security boundary is required before initial dispatch under Gate D.

See [tenant propagation](../06-contracts/tenant-context.md), [execution job](../06-contracts/execution-job.md) and VAL-009 in the [register](../13-development/open-issues-and-validation.md).
