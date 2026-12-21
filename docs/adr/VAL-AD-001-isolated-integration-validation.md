# VAL-AD-001 — Isolated Integration Validation Environment

Status: **Accepted direction**, explicitly approved by
`ORG-R05-H02-OWNER-AUTH-001`. Source implementation is pending Owner execution;
acceptance of this direction is not executable evidence or engineering acceptance.

## Decision

Integration fixtures may commit only in a positively attested, independently
isolated, disposable validation deployment. Runtime authorization assertions use
separately authenticated product runtime identities with unchanged grants.
Retained structural migration is a different, evidence-gated Owner operation
and never creates integration fixtures.

This supersedes H01's single rollback-only physical fixture transaction
requirement, not the product's transactional/security model. No trigger/RLS
disablement, session-authorization impersonation, frozen SQL changes, runtime
privilege additions or general fixture product API is permitted.

## Mechanics and boundaries

See [H02 handoff](../13-development/acc01-org-ux-r02-r05-h02.md).
Validation tooling is an infrastructure adapter, outside domain/application and
product runtime composition. Reuse the canonical schema installer and original
hash-pinned migration sequence. Use a validation-only authenticated coordination
login, SERIALIZABLE fixture transactions, scoped validation-only policies and
the existing coordinated principal-disable capability.

Owner executes all tooling, credential generation, SQL, Docker, tests and cleanup.
Unique run/project/database/volume/network and a dynamic numeric-loopback
endpoint prevent retained-resource reuse. Durable ownership/evidence precede
destructive disposal; uncertain ownership yields cleanup pending, never prune.

The initial concrete suite is R02. Future suites may reuse ownership, lifecycle,
credential and evidence functions but require their own bounded fixtures/probes.
There is no plugin framework, general automation service or new product feature.
No new dependency is introduced. Gate A BLOCKED; Production DISABLED.

### H02-R01 connectivity clarification

Owner's H02-R01 correction permits a dedicated **non-internal bridge** for
effective dynamic loopback-only publication on Docker Desktop. This preserves
resource membership and ingress isolation, not internal-network egress denial:
outbound NAT/routing may be available. No silent egress equivalence is claimed.
The exact old internal/no-port failed topology gets a separate cleanup-only,
authenticated container-local read-only attestation path; it cannot be reused
for behavioral validation. See [R01 mechanics and Owner commands](../13-development/acc01-org-ux-r02-r05-h02-r01.md).
