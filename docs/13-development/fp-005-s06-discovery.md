# FP005 S06 — scope discovery and protected Identity/Audit integration blocker

Status: **FP005-S06_BLOCKED_PROTECTED_IDENTITY_AUDIT_INTEGRATION**.
No S06 source mechanism is claimed implemented or offline validated.
[Owner acceptance and authorization](fp-005-s05-owner-engineering-acceptance.md)
records S05/H01 bounded acceptance and S06-OWNER-AUTH-001.

## Verified checkpoint

SHA256 `7d48631791c65d985d854a5e744ef6197338f39924c5c66229f4311d778963bf`;
102 proposed / 23 modified / 79 new / 100 direct / 1892 protected /
18 exclusions / two self exceptions. Git branch/HEAD/tree/origin, complete
status, empty index, detached hash and all bindings verified before writes.
S04 and pre-H01 snapshots verified; accepted S05/H01 artifacts remain unchanged.

## Authoritative scope mapping

The Owner's S06 task supplies the current stage title, Capability & Runtime
Activation, and WP-S06-01–09 execution framework. Existing repository contracts
bound it as follows; the framework is not a new public capability registry.

| Requirement | Authoritative source | Existing / required integration | Invariant / validation |
|---|---|---|---|
| WP-S06-01 capability ownership/readiness | fp-005-s03-initial-administration.md:36–40; fp005_target.py:38–118 | Existing SQL function privileges and fail-closed management sentinel; final bounded capability ownership, target/revision revalidation remain S06 work | No direct runtime tenant/Audit table rights; no invented public capability states; live privileges S08 |
| WP-S06-02 composition | fp-005-resumed-engineering.md:128–142; dependency-rules.md; ADR-060 | Existing Identity service, resource/SEC01/Policy/Context/Audit ports; compose without duplicate subsystem | Mandatory dependencies, no Memory fallback or import-time acquisition; composition tests pending |
| WP-S06-03 management | fp-005-s04-management-context.md:36,72,129–130 | Same-root coordinator, authorization/revalidation; authorized discovery IDs before hydration/search/count/page | READ COMMITTED; Identity→Organization→Governance; ContextRead unchanged; runtime tests pending |
| WP-S06-04 canonical Audit | audit-event.md:28,32–42; S05-AD-001–011; fp-005-s05-h01-review.md | Same-root success; sequential post-rollback Audit; current Identity reader conflicts with valid management platform history | No skipped history/digest bypass, replay or fabricated outcomes; blocker below |
| WP-S06-05 diagnostics | S05-AD-012–020; fp-005-s05-canonical-audit.md S06 backlog | Existing LoggingOperationalDiagnostics; actual injection/readiness and controlled output still required | Closed codes/correlation, no production handler or delivery claim; offline tests pending |
| WP-S06-06 lifecycle | fp005_unit_of_work.py:26–32,130–159; fp005_audit_roots.py; AD-011/017 | Existing owner and discard paths; outer composition must release handles, preserve startup uncertainty | No prior physical connection reuse or overlapping roots; doubles pending, real pool S08 |
| WP-S06-07 guards | fp005_target.py; RuntimeConfig/ApplicationRuntime; Owner task §§5,12 | Existing disabled/fail-closed behavior; readiness is not release authorization | No Gate A bypass or operational activation; tests pending |
| WP-S06-08 validation | rapid-feature-development.md; accepted H01 command/evidence; Owner task §15 | Preserve full 822-test baseline; add S06 integration/security cases after blocker resolution | No weakened tests/new skips; not executed in this discovery |
| WP-S06-09 preservation/handoff | Owner task §16; fp-005-infrastructure-handoff.md; S03/S04 handoffs | Add acceptance/discovery evidence and exact snapshot only | No protected changes; preserve two self exceptions and all original bytes |

Scope discovery is partial: logging readiness and final capability/composition
design are not represented as fully resolved after the protected-source stop.
Existing `organization.fp005_management_allowed()` is referenced by the target
verifier; presence of that reference is not proof of an implemented capability.

## Reproduced blocker — not a reopened decision

**Requirement:** reuse one canonical Identity service and one platform Audit
history while integrating accepted SEC01 organization.create resource attribution;
preserve integrity, mandatory Audit, existing Identity behavior and protected paths.

**Affected protected path:**
`packages/persistence/src/eaag_persistence/fp004_identity.py`

Original protected SHA256:
`0900ef9241a39a564fb575f484f494871d787325265f500732b3a409361abce4`.

`reconstruct_platform()` lines 31–42 rejects ANY non-null resource_id/kind/revision.
`CanonicalIdentityTransaction.stage_audit()` lines 94–100 reads the entire
`audit.fp004_platform_history()` and invokes that reader before appending.
`CanonicalIdentityStore.begin()` lines 140–143 fixes this transaction class;
there is no reader-injection hook.

The accepted S05 `FP005InitialCanonicalAudit` requires organization.create on
platform scope with the newly created Organization resource.
`FP005AuditParticipant` writes it to the SAME canonical platform partition.
`audit.fp004_platform_history()` returns the full platform partition, not an
Identity-only filtered chain.

Offline reproduction constructed an immutable canonical organization.create
SUCCEEDED event with authenticated actor and Organization resource, created its
valid AuditRecord digest, and presented the same row to both readers:

1. `reconstruct_management_platform([row]) == [record]`: PASS, canonical digest verified.
2. `reconstruct_platform([row])`: DependencyUnavailable,
   **Unsupported platform Audit representation**.

No connection, migration, credentials, Docker or services are used. This is a
confirmed source interoperability defect, not demonstrated live database failure.

**Impact:** after a valid management platform event is present, the existing
Identity transaction cannot extend that history. Mandatory Identity Audit thus
fails closed; login/session/bootstrap/revocation paths needing Audit may become
unavailable. It is not evidence of an authorization bypass. Filtering out the
management event would invalidate full-chain verification; dropping its resource
would violate accepted SEC01 attribution. Diagnostic logging cannot repair it.

## Minimum Owner decision needed

Recommended: explicitly authorize bounded modification/reclassification of the
protected `fp004_identity.py` reader (or a narrow shared-reader hook in the same
file), retaining the single canonical writer/service, schema/digest/link checks,
closed Identity write taxonomy and resource-free Identity event gate.
The history reader must validate accepted resource-bearing management facts
without permitting Identity to emit arbitrary resource events.

Alternative requiring explicit design approval: a scoped FP005 extension point
that reuses the same canonical Identity transaction writer and shared history
validation without monkeypatching, copying the writer, a second Identity service
or a parallel Audit subsystem. The current base class has no such hook; silently
cloning/overriding its entire writer is not used as a preservation workaround.

Authorize exact supporting protected regression test paths separately if review
finds them necessary; this request does not seek blanket test modifications.
New additive offline regression tests can cover mixed history, correct digests/
links, tampering, foreign scope and unchanged closed Identity writes.

S05-AD-001–029 and S06 authorization are not being re-requested. The decision
needed is specifically protected source change-control, per Owner task §16.1/20.
The protected file is UNCHANGED and remains a protected binding.

## Stage boundaries / handoff

S07: S03 handoff lines 38–40 assigns forward migration-chain wiring into the
Owner-operated harness. It is NOT_STARTED; no S06 issue is moved there to claim
completion. Preserve accepted exact graph and historical migration bytes.

S08: S04 handoff and accepted S05/H01 review retain guarded branch-specific
migrations, syntax/ownership/privileges/RLS, physical atomicity, READ COMMITTED,
locks/concurrency/SQLSTATE, real connection/pool cleanup/discard, Audit-only
failure, capacity and crash-window testing. It is NOT_STARTED and not executed.

No S06 targeted/combined regression was executed at this stop. Historical
803 PASS/19 SKIP are not new S06 results. Only checkpoint verification,
source-level reproducer and documentation/tool quality checks are new evidence.
Gate A BLOCKED; Production DISABLED; A01–A55 unchanged; FP006 NOT_STARTED.
