# H08 PostgreSQL authorization closure review — incomplete

Status: **INCOMPLETE_STATIC_REVIEW_DIAGNOSTIC_INVENTORY_AUTHORED**.
The requested AUTHORIZATION_CLOSURE_REVIEW_READY milestone is **not claimed**.
Gate A BLOCKED; Production DISABLED.

## Evidence boundary

Owner reports all eight source gates and Preflight passed. Fresh H08 preparation
failed with 42501 at enrollment-authority-and-audit; schema and fixtures committed,
enrollment rolled back. This is not a proven denied object or matched server
statement. The exact deployed candidate is
`558bb24f61e5c0bcad1a8e4c1ba4f95bde3fb4569c85fcf98e59abcdb53fca6d`,
run `nexus-val-d8b2281e149d4619b3c02175d5a6d150`.
No live catalog observation has been performed by the assistant.

The new diagnostic source pin is separate from that deployed candidate. The
historical inventory, ownership, preparation evidence and target are not rebound.
The current candidate inventory is deliberately not refreshed for diagnostic edits:
that would change the historical deployed-source identity.

## Reviewed reachable graph (not a complete transitive closure)

All named IAM capability functions below use SECURITY DEFINER and fixed
`search_path=pg_catalog`; the original session_user survives role transitions.
Schema USAGE is required independently of function EXECUTE.

```text
operator
  -> enroll_platform [s02_owner]
       -> principals SELECT FOR SHARE/UPDATE; authorities SELECT/INSERT
       -> platform_chain_lock [audit_writer]
            -> platform_chain_state SELECT FOR UPDATE under FORCE RLS
       -> iam_p01_append_platform [audit_writer]
            -> audit.events duplicate SELECT
            -> platform_chain_lock [audit_writer]
            -> events INSERT RETURNING sequence (+ sequence USAGE + SELECT policy)
            -> outbox INSERT (+ policy EXISTS against visible events + FK)
            -> platform_chain_advance [audit_writer]
                 -> chain SELECT predicates / UPDATE / singleton RLS / monotonic head
operator
  -> admit_subject [s02_owner]
       -> principals locks; organization_active [organization_read]
       -> admissions INSERT; select organization; scoped_head [audit_writer]
       -> append_scoped [audit_writer]
            -> workspace SELECT; integrity_status -> integrity_lock [audit_delivery]
            -> event/outbox reads; scoped INSERT RETURNING; outbox INSERT
management
  -> authenticate [s02_owner] -> sessions/principals/credentials
  -> directory/read [s02_owner] -> require -> has_permission [governance_read]
       -> platform_permissions [governance_read] -> context_session [identity_read]
       -> acc01_membership [organization_read]
       -> acc01_roles / acc01_workspace_roles [governance_read]
       -> member / eligible_scopes / workspace_effective [organization_read]
       -> activity [audit_writer] -> permission/member -> bounded events SELECT
  -> execute [s02_owner; clears selected organization at entry]
       -> authenticate / require; scope binding; select organization after permission
       -> principal CREATE/UPDATE; sessions revoke; membership add/status transitions
       -> lifecycle [identity_cap] -> continuity [governance_cap]
       -> subject_organizations [organization_read] / assert_coverage [governance_cap]
       -> record_receipt [s02_owner; actor/scope/action FORCE-RLS]
       -> emit_audit [s02_owner] -> platform or scoped Audit path
Identity login
  -> history_bound/page [audit_writer] -> chain/events bounded history
runtime readiness
  -> attestation + exact ledger/role/ACL checks (not a Policy Allow)
```

General platform/scoped role mutation is not in the P01 execute action list.
Role reads for authorization and continuity do not authorize role administration.
P01 enrollment is its own operator-only authority assignment, not general RBAC.

## Actual new static conclusions

1. **INSERT alone is insufficient**, but the reviewed source does not establish a
   missing platform SELECT policy: fp004_platform_writer_read is
   `scope_type='platform' AND organization_id IS NULL`, with no event-type filter.
   It admits enrollment role-assignment visibility for duplicate lookup and
   INSERT RETURNING. The prior hypothesis that platform SELECT must receive an
   event-type expansion is unsupported.
2. The outbox platform INSERT policy uses pending/zero-attempt defaults plus EXISTS
   on the visible platform event. The separate platform SELECT above supplies
   visibility. FK/internal trigger checks must not be confused with ordinary
   caller RLS. No outbox permission change is justified by 42501 alone.
3. s06 grants writer SELECT/INSERT on events/outbox and USAGE/SELECT on audit_sequence.
   fp005_008 grants writer SELECT/UPDATE on the FORCE-RLS chain table and its
   singleton FOR ALL policy. The helpers are writer-owned, so owner implicit
   function EXECUTE applies to their internal calls. No grant to a runtime login
   is needed for those internal edges.
4. H07 audit schema USAGE and chain-helper EXECUTE for s02_owner are present in
   frozen 006 source. 007 separately adds the constrained platform INSERT policy
   and root-only activity EXECUTE. Live existence/body/policy state is unverified.
5. 42501 can arise from explicit enrollment eligibility/session/isolation guards,
   append guards, schema/ACL failures or RLS checks. A Python operation label
   cannot distinguish them. Provisional authority rollback says nothing about
   which nested statement failed.
6. The existing historical inspector is deliberately bound to H07/006. Repointing
   its constants to H08 would destroy that diagnostic contract. A new explicit
   H08 mode now retains the existing command/tool and leaves historical mode intact.
7. An ACL-only function-edge list does not close authorization: column grants,
   trigger calls, FORCE-RLS owners, SELECT predicates, nested projections and
   unknown expressions remain independently relevant.

No **new confirmed source-level permission defect** has been established by the
review completed so far. This is not a declaration that no defects exist.

## Matrix and consolidated catalog diagnostic

Machine-readable draft:
`docs/acc01-iam-p01-h08-authorization-matrix.json`.
Fifteen reviewed path groups have stable edge IDs, required predicates, role
transitions, source references, expected/source-defined outcome, null live outcome,
classification and coverage. UNRESOLVED is deliberate, not equivalent to allowed.
It is a path-level draft, **not** the requested exhaustive operation-level matrix.

Existing inspector extension:
`scripts/iam_p01_h08_permission_inspect.py --authorization-closure`.

Before any Docker/SQL it checks a separately pinned diagnostic source manifest,
the exact H08 directory, original ownership candidate/image, preparation operation
and transaction evidence, and path reparse safety. Existing validation helpers
verify Docker IDs/labels/image/topology and numeric loopback. A READ ONLY SQL
transaction then checks database/session/current user, cluster, marker, installation
and the exact 007 ledger. It inventories all Identity/Organization/Governance/Audit
functions, owners, secdef/search paths, body hashes and ACLs; roles and memberships;
relations, RLS/FORCE RLS, table/column ACLs, effective table/sequence rights; schema
USAGE; separate policy USING and WITH CHECK recognition evidence; and triggers.
No application function or policy SQL is evaluated; no DML or role change occurs.
The connection rolls back and the engine is disposed.

Existing bounded server logs produce aggregate sanitized permission/RLS counts.
No matched backend context or exact failing statement is inferred. Raw function
bodies, raw policy expressions, raw logs, credentials and principal data are excluded.
Unavailable target or failed attestation returns a blocking status.

Successful catalog collection reports
`READ_ONLY_CATALOG_INVENTORY_COMPLETE_STATIC_CLOSURE_PENDING`, explicitly not
authorization closure or behavioral acceptance. The JSON is written to stdout;
the failed deployment is not modified.

## Regression authoring and remaining work

`tests/identity/test_iam_p01_h08_inspect.py` adds pure tests for exact H08
candidate/run/image/diagnostic binding, source-pin failure before external effects,
read-only SQL boundary and unknown classifications. Tests are authored, unexecuted.
Existing expression grammar tests retain fail-closed UNKNOWN behavior.

Outstanding before the requested milestone:

- Finish reviewing all historical migration definitions and transitive built-in,
  CHECK/trigger, continuity, authentication, session, projection and readiness edges.
- Expand the matrix to individual object/column/sequence/function/policy operations,
  all supported actions/events/scopes, and all intentional negative/cross-tenant edges.
- Compare live function/policy hashes and ACLs with exact effective source expectations.
  The catalog collector does not yet perform a complete matrix-driven comparison.
- Design named behavioral tests per edge: valid/invalid actor/session/scope, missing
  nested privilege, INSERT RETURNING and UPDATE read predicates, stale/foreign
  workspace, receipt binding, queue/integrity denial, role transitions, and atomic
  rollback of authority/event/outbox/chain. No test may disable RLS or broaden grants.
- Improve sanitized historical log association if the existing retained logs provide
  adequate backend/session/timestamp context; aggregate counts are not attribution.

## Remediation disposition / reusable contract gate

**No permission or migration remediation is implemented or proposed as proven.**
Preserve all failed targets and frozen source. Obtain the catalog evidence and
finish the operation-level review before specifying minimal exact grants/policies.
Do not broaden SELECT/INSERT policies speculatively, grant runtime table access,
PUBLIC access, owner membership, BYPASSRLS or disable integrity/RLS.

Proposed future authorization-contract stage: fixed source/target pins; exhaustive
effective catalog comparison against reviewed edge expectations; separate unknown
versus drift versus intentional-denial results; then named positive/negative
behavioral PostgreSQL regressions on a newly authorized isolated target, including
atomicity and chain/outbox integrity. Catalog success never substitutes for those
behavioral tests or grants acceptance.
