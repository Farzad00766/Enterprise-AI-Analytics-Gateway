# FP-005 — Organization, Workspace and Context

Status: **EAAG-FP-005_IN_PROGRESS**. No engineering acceptance. FP006 NOT_STARTED.
Gate A BLOCKED; Production DISABLED. Product ORACLE NEXUS, internal identifier EAAG.

Latest [resumed executable implementation and actual evidence](fp-005-resumed-engineering.md)
supersedes the original implementation checkpoint below. Controlled Memory/HTTP
and frontend management are now present; PostgreSQL source/runtime and remaining
integration work are still incomplete. [Current Memory startup](fp-005-owner-startup.md).

## Verified execution baseline

Repository `E:\Enterprise AI Gateway`, branch main,
HEAD `c6b2561f1adb30ed80b343beecd31d7f393eeef4`,
tree `fd90f79eb30da2d617e1cd8d250c1c5d3a26bb76`,
origin `git@github.com:Farzad00766/Enterprise-AI-Analytics-Gateway.git`.
Staged index empty; exactly 18 approved exclusions initially present, hashes match.
FP004 inventory/acceptance hashes verified against Owner values.
Initial snapshot: excluded local `.tools/fp005/initial-execution.json`, containing
1915 tracked raw SHA256/Git blob bindings, exact initial status and 18 exclusions.
Working bytes need not equal raw baseline blobs; no normalization.

## OWNER_APPROVED decisions

| ID | Approved direction |
|---|---|
| FP005-D01 | Multiple independent organizations per installation |
| FP005-D02 | Independent Workspace authorization, no organization membership inheritance |
| FP005-D03 | Atomic organization + one Default Workspace |
| FP005-D04 | Create/read/update/suspend/reactivate; no physical delete |
| FP005-D05 | Minimum existing Policy capabilities; full access administration remains FP006 |
| FP005-D06 | Immutable Workspace owning organization; no transfer |
| FP005-D07 | Request-authoritative context switching without logout |
| FP005-D08 | Integrated backend and frontend package |
| FP005-D09 | Accepted dual-profile ports; platform Audit budget review first |
| FP005-D10 | Organization/Workspace/Context only |

**FP005-SEC-01 OWNER_APPROVED** by explicit follow-up answer “تأیید workflow محدود”:
an operator-controlled initial administrator workflow using existing Governance/
Organization ports, least-privilege exact organization and independent workspace
membership/grants, Policy checked and committed with organization/default/Audit.
The existing platform grant remains only `organization.create`. No implicit
administrator, automatic all-workspace access or general FP006 UI/API.
This additional security decision resolves authority direction; its coordinator,
Policy action extensions and persistent capability implementation remain work.

## Canonical semantics and traceability

Preserve OrganizationId/WorkspaceId/ResourceName/ConcurrencyVersion, owner/timestamps
and settings. No parallel tenant. Canonical identifier serves machine identity;
no unsupported freeform slug/description column added by assumption.
Default Workspace uses existing ID generator (global repository identity) and
name `Default Workspace`; not a repeated global ID `default`.
No automatic membership elevation comes from aggregate creation.

Existing organization suspension is an idempotent no-op with matching version;
retained for compatibility. Reactivation only from suspended. Workspace transition
repetition denies; stale revision denies; owning organization must be active.
Organization suspension never rewrites children; reactivation leaves independently
suspended workspaces suspended. New typed pending domain events are not canonical
Audit acceptance by themselves.

Canonical final acceptance identifiers are exactly Owner A01–A55, not renumbered.
Existing organization requirements and FP004 identity contracts remain intact.
Current tests cover isolated parts of A12–A13/A17/A20/A24/A25 only, not complete
acceptance of those criteria. A01 is baseline evidence, A55 preservation remains
continuously verified. Full A01–A55 execution matrix will be maintained in closure;
all unimplemented runtime/frontend/SQL criteria must remain BLOCKED, never N/A.

## Actual implementation checkpoint

- Extended existing domain lifecycle, no new entity or authorization subsystem.
- Added `CreationService.create_organization_with_default`, reusing the original
  create path with both repositories and two required intents in one UnitOfWork.
  Original create entrypoint remains behavior-compatible for accepted callers.
- Existing administrator/Policy facts stay mandatory. No ungoverned success path.
- Tests explicitly use synthetic application-port fixtures; not real Policy
  authorization, canonical durable Audit, runtime Memory or SQL proof.
- Runtime/API/Frontend and operator grant coordinator are not yet implemented.

[Reuse/security gaps and protected target proposal](fp-005-reuse-assessment.md).
