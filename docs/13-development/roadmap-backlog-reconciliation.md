# Legacy engineering backlog reconciliation

[Architecture phases](development-roadmap.md), [engineering epics](implementation-backlog.md), [Phase 1 tasks](phase-01-backlog.md), [validation register](open-issues-and-validation.md), [requirements traceability](../02-requirements/requirements-traceability.md) and [readiness gates](readiness-gates.md) retain their own status and acceptance criteria. This mapping assigns planned work without advancing it. The new product delivery roadmap supersedes sequencing and first-release scope guidance in legacy drafts. The hard security prerequisites and architecture direction remain applicable.

| Legacy phase and epic | Delivery mapping | Decision and readiness links |
|---|---|---|
| 0/0.1, BL-000 | M0 and FP-001, F0 evidence preserved | RD-P01/08/09, VAL-001/002 |
| 1, BL-001 | M1 F1 and M7 F3, capability controls enter F2 | RD-P03, PD-010, ADR-020/022/026/027/039/040, Gate A |
| 2, BL-002 | M2 FP-009–015 and M6 FP-038–045 | RD-P04, PD-008, ADR-018/019, Gate B |
| 3, BL-003 | M4 FP-023–029 and TS-008/009 | RD-P05/07, PD-009, Gate C |
| 4, BL-004 | M2 FP-013–015, M4 FP-026–029 and M6 FP-040 | PD-008, RD-P04/05, ADR-022, Gate D |
| 5, BL-005 | M3 FP-016–022 with M4 and M5 publication increments | PD-007, RD-P06, ADR-036, Gate E |
| 6, BL-006 | Full pipeline runtime and visual designer deferred, typed execution/results remain reusable | RD-P02/05, Gate F where applicable |
| 7, BL-007 | M5 FP-030–037 uses unified governed capabilities independent of full pipeline delivery | PD-003/011, RD-P05/06, ADR-016, Gate F |
| 8, BL-008 | M2 Workbench, M4 visual semantic designer and M5 workspace/results | PD-006 extended by PD-011, RD-P07. Advanced BI/dashboard work deferred |
| 9, BL-009 | M7 FP-046–054 operational readiness and acceptance | PD-004, RD-P02/03, ADR-023, applicable Gates A–F |
| BL-101/102/201 | Reconcile approved six connectors and base result UX with M2/M5/M6. Retain other enhancements as future work | RD-P02/04/09, existing acceptance rules |

## Phase 1 crosswalk

| Existing tasks | New packages | Evidence and constraints |
|---|---|---|
| P1-001, P1-002, P1-003 | FP-002/003, FP-008 | Slice 01 ports/tooling and Slice 02 authorized PostgreSQL isolation evidence. Dependency approval and authoritative composition remain scoped. |
| P1-004, P1-005 | FP-005 | Slice 01 aggregates and Slice 02 persistence are reusable. Authoritative, governed management remains gated. |
| P1-006, P1-013 | FP-004/046 | Slice 03 identity/session evidence. VAL-016 and bootstrap/recovery still apply. Optional OIDC does not delay independent analytical design. |
| P1-007, P1-008 | FP-006 | Slices 04/04.1 scoped access, governance and coordinator evidence. Protected role/membership changes require authoritative policy and audit. |
| P1-009, P1-010 | FP-002/004–007/048 | Slices 05/05.1 context and Policy reference evidence. Historical dispositions are partial in assessed scope. |
| P1-011 | FP-007/048 and dependent effects | Partial. Slices 06–06.4 and 07.2 attribution are bounded. VAL-017 open and INT-R03 unresolved for production. |
| P1-012 | FP-007/010/030/047 | Partial. Slice 07 Broker and attribution evidence. VAL-013 open and required before real credentials. |
| P1-014, P1-015 | FP-002/004–008/048 | Gate A and existing protected REST prerequisites remain. Only authorized isolated routes may be demonstrated before approval. |
| P1-016, P1-017, P1-018 | FP-003/008 and FP-046–054 | UI remains untrusted. Acceptance depends on actual denial and gate evidence. M1 demonstration grants no Phase 1 or production acceptance. |

[Slice 07.2 bounded engineering acceptance](slice-07-2-final-engineering-acceptance.md) and [historical isolated-target discrepancy](slice-07-2-historical-discrepancy-record.md) remain evidence, including unresolved attribution and preservation boundaries. Earlier slice dispositions and acceptance records remain binding within their tested scope. ADR-036 is accepted. ADR-037/038/041/045 and ADR-060 mechanics remain proposed. Proceed through existing decision review if a package depends on unresolved protected mechanics. [ADR register](../adr/index.md)

## Validation and readiness crosswalk

| Register and gate | Planned packages and constraints |
|---|---|
| VAL-001/002 | FP-002/003, all technology/driver packages, FP-051/054. Require reviewed licensing and compatibility before dependency approval. |
| VAL-003 and Gate E | FP-021/022, TS-007 before runtime decision. |
| VAL-004/005/009 and Gates B/D | FP-009–015/026/038–045. Validate dialect, scope and dispatch. VAL-005 remains open for deferred federation and any applicable limits. |
| VAL-006/013/016/017 and Gate A | FP-002 and FP-004–008, plus every related protected feature. FP-046–049 consolidate operational evidence and do not delay mandatory feature controls. |
| VAL-007/008 | Untrusted extensions and advanced BI stay future scope. Resolve respective applicability at FP-049/054, with validation before enablement. |
| VAL-010/011/012/014 | FP-050–052 and FP-054 cover capacity, SLO, offline distribution and recovery. |
| VAL-015/019 | FP-016/019/023/028/033/044 where publication mechanics or resource schemas are applicable. |
| VAL-018 | No entitlement enforcement assumed. FP-054 records its disposition if proposed. |
| INT-R01/02/04 | Preserve the accepted isolated rejected-quarantine-mutation, exact Policy inspection and staged migration/test evidence. FP-048/049/054 carry the applicable limits into readiness review. See the [Slice 06.4 closeout](phase-01-slice-06-4-closeout-report.md). |
| INT-R03 | Production audit integration remains unresolved. Track in FP-048/049/054 and before any applicable production trust or audit claim. |
| Gate C and Gate F | FP-023–029 semantic validation and FP-030–037 assistant security; future pipeline evaluated under its own scope. |

Gate A remains Blocked and production Disabled. Gates B/C/E/F remain not evaluated, and D remains blocked for execution per the existing register. No gate or issue closes through mapping alone.

## Hard dependencies and eligible parallel work

- FP-002 and FP-004–006 must fail closed before exposing protected operations. FP-007 is integration work. Applicable tenant, policy and audit controls belong in each earlier protected path. P1-015 remains gated. Separately authorized in-memory or fake-port development can expose only health/readiness and synthetic demonstrations, with no real identity, source, secret, audit store or protected effect.
- Apply secret protections before real connector or provider credentials and mandatory audit before protected effects. FP-047/048 consolidate operational readiness. FP-049 consolidates release tests, while deny cases belong to every affected feature.
- FP-040 precedes all use of local analytical processing. TS-007 precedes MCP runtime selection, TS-008 resolves one primary semantic backend before integration, TS-002 precedes broad UI implementation.
- Prepare connector contracts and evaluate non-reference connectors in parallel as authorized. PostgreSQL is the reference preference. Frontend shell and inert runtime composition can proceed independently after approval, while authenticated integration needs shared contracts and applicable gates.
