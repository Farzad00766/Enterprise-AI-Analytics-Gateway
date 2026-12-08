# ADR-060: Local Security Transaction Participants

- **ID:** ADR-060
- **Title:** Local Security Transaction Participants
- **Status:** Proposed

## Context

Independent Identity/Governance commits cannot preserve shared administrator invariants.

## Problem statement

Coordinate strict local invariants without unrestricted cross-context runtime privileges.

## Decision

Propose one physical PostgreSQL transaction, explicit participants, narrow static database
capabilities and authoritative projections. Tenant transactions use SERIALIZABLE with
principal/organization advisory locks; bootstrap retains its installation lock.

## Considered alternatives

Sequential commits/compensation lack strict atomicity. Shared owner/unrestricted SET ROLE
violates least privilege. Distributed transaction/workflow infrastructure is unnecessary.

## Decision rationale

Preserve bounded-context ownership and reuse the existing local transaction stack.

## Positive consequences

One commit/rollback owner; eligibility projections expose no credential material.

## Negative consequences

SSI conflicts, capability ownership and deployment-grant complexity need security review.

## Implementation constraints

No retries, general workflows, production composition or implicit permission inheritance.
See [mechanics](../13-development/slice-04-1-coordination.md).

## Security implications

Fixed safe search paths, no dynamic SQL/runtime role memberships/BYPASSRLS. Synthetic
operator/audit evidence cannot enable production. VAL-006/013/016/017 remain open.

## MVP impact

Only authorized isolated P1-002/004/006/007/008 and P1-013 coordination refinement.

## Related ADRs

[ADR-026](ADR-026-hybrid-modular-architecture.md),
[ADR-029](ADR-029-domain-driven-design.md), [ADR-030](ADR-030-hexagonal-architecture.md).

## Related technical specifications

[Coordination refinement](../13-development/slice-04-1-coordination.md).

## Open issues

New migrations/privileges/SSI races await user PostgreSQL execution. Production operator
verification, durable audit, lifecycle retention and emergency recovery remain blocked.
