# Platform Foundation trust and management flows

Status: logical runtime design, not deployed services. PAP/PIP/PDP/PEP and secret/audit labels are module/port responsibilities in the existing modular architecture, not extra microservices.

## Tenant context construction and propagation

```mermaid
flowchart LR
  C[Untrusted HTTP or MCP selectors] --> A[Authenticate and map principal]
  A --> M[Authoritative membership and resource ownership]
  M --> T[Validated TenantContext]
  T --> U[Management use case]
  T --> J[Scoped immutable job]
  J --> W[Separately authenticated workload]
  W --> V[Current caller policy and delegated audience check]
  V --> E[Permitted analytical effect in later phase]
  E --> O[Reauthorize output recipient]
```

## Policy management versus protected effects

```mermaid
flowchart TB
  ADMIN[Authorized policy editor] --> PAP[PAP validate version publish]
  PAP --> STORE[Authoritative policy revisions]
  PIP[PIP trusted identity resource environment attributes] --> PDP[Product PDP]
  STORE --> PDP
  REQ[Verified request and tenant] --> PEP[Ingress PEP]
  PEP --> PDP
  PDP --> D[Decision plus mandatory typed obligations]
  D --> CHECK[Reject non-allow stale or unsupported obligations]
  CHECK --> PLAN[Planner and runtime PEPs]
  PLAN --> OUT[Result cache storage AI BI output PEPs]
  OUT --> AUD[Required audit intent and outcome]
```

## Secret resolution

```mermaid
sequenceDiagram
  participant U as Authorized requester
  participant W as Authenticated workload
  participant P as Policy and tenant resolver
  participant A as Durable audit intent
  participant B as Secret capability broker
  participant S as Approved secret provider
  U->>W: Scoped delegated analytical request
  W->>P: Current purpose source audience scope and expiry
  P-->>W: Allow with enforceable obligations
  W->>A: Persist required secret-access intent
  W->>B: SecretReference and validated access context
  B->>S: Resolve minimal scoped capability
  S-->>B: Provider capability or adapter-only material
  B-->>W: Expiring audience-bound handle
  B->>A: Redacted resolution outcome
```

## Audit mutation and effect guarantees

```mermaid
sequenceDiagram
  participant U as Application use case
  participant D as Owned PostgreSQL unit of work
  participant I as Durable audit intent
  participant X as Protected effect adapter
  participant A as Audit delivery and integrity store
  U->>D: Begin scoped versioned command
  D->>I: Persist mutation and mandatory intent atomically
  I-->>D: Durable or reject transaction
  D-->>U: Commit only when guarantees hold
  U->>X: Execute authorized effect if required intent exists
  X->>I: Append terminal outcome or recoverable pending state
  I->>A: Idempotent ordered-by-source delivery
  A-->>I: Receipt or bounded retry and fail-closed admission
```

The effect sequence is conceptual; authentication/secret/external calls do not hold long database transactions. A failed mandatory audit store denies new effects; transport outage may use only approved durable intent/backlog behavior. See [tenant](../06-contracts/tenant-context.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md) and [audit](../06-contracts/audit-event.md) contracts.
