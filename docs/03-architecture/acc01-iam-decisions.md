# ACC-01-IAM — Owner authorization and decision register

## IAM-P01-OWNER-AUTH-001

The Owner explicitly approved the backend gap analysis, implementation plan,
seven-section Pencil baseline subject to bounded engineering corrections, and
three-package sequence. Immediate **P01 implementation only** is authorized.
The ten original IAM decisions and seven accepted ORG decisions remain binding.
This record captures the Owner instruction, not engineering acceptance.

Published starting commit: `9ce8e8944783296704c2366d16ebf4ff8ef666a6`.
Accepted retained revision: `acc01_005` (Owner attestation; not queried here).
P01 Identity & Membership; P02 Access Management; P03 Authentication & Service
Identities. P02/P03 implementation is not authorized by this task.
Only Owner executes tests, validators, builds, dependencies, Docker/runtime,
database/migration and Git-write operations. Gate A BLOCKED; Production DISABLED.

## Accepted decisions

IAM-AD-001–010 remain as transcribed from the actual USR-04 Pencil register in
`../13-development/acc01-iam-backend-gap-analysis.md`: platform identity, hybrid
authentication, independent multi-level lifecycle, Organization groups, hybrid
RBAC/ABAC, scoped system/custom roles, direct/group assignments, explicit
inheritance/bounded delegation, centralized evaluation/explainability and dedicated
service accounts. No missing detailed mechanics are inferred from those labels.

| ID | Owner-approved direction | Package |
|---|---|---|
| IAM-AD-011 | Scoped identity directory: explicit platform authority for global discovery; Organization administrators see only authorized Organization identities; authorize before search/filter/count/sort/page; prevent foreign enumeration | P01 |
| IAM-AD-012 | Independently identifiable identity, Organization/Workspace/group membership and role operations; authoritative supported outcomes; never retry successful creation after a later failure; safe receipts and ambiguous-outcome reconciliation; no assumed cross-operation atomicity | P01, extended P02 |
| IAM-AD-013 | SELF default, DESCENDANTS and SELF_AND_DESCENDANTS subject to authorized scopes, bounded delegation, mandatory Policy and accepted hierarchy; full assignment management P02 | Preserve P01; implement P02 |
| IAM-AD-014 | One-time service credential reveal; UI maximum 60 seconds; no later recovery, logging, Audit material, ordinary reads or persistent browser storage | P03 |
| IAM-AD-015 | Suspended groups preserve records but cease contributing effective access; reactivation cannot override independent revocation/identity/Policy restrictions | P02 |
| IAM-AD-016 | P0 Principal × Scope × Operation; resources only with authoritative contracts; existing central evaluator, not parallel authorization | P02 |

These six records supersede the analysis's prior missing-proposal-input finding.
They do not automatically resolve values absent from the instruction, such as
new static capability grants or membership storage transition mechanics.
ORG-AD-003's existing workspace-only descendant modes and independent target
membership remain enforced; do not broaden them implicitly.

## Restored original journey register

| Original ID | Approved journey | Coverage owner |
|---|---|---|
| IAM-UJ-001 | Create user | P01 |
| IAM-UJ-002 | Add existing user to organization | P01 |
| IAM-UJ-003 | Add user to workspace | P01 |
| IAM-UJ-004 | Create group and manage members | P02 |
| IAM-UJ-005 | Create custom role | P02 |
| IAM-UJ-006 | Assign role directly | P02 |
| IAM-UJ-007 | Assign role to group | P02 |
| IAM-UJ-008 | Assign role with explicit inheritance | P02 |
| IAM-UJ-009 | Inspect effective access | P02 |
| IAM-UJ-010 | Suspend/reactivate identity or scoped membership | P01; group implications P02 |
| IAM-UJ-011 | Revoke membership or role assignment | Membership P01; assignment P02 |
| IAM-UJ-012 | Create service account | P03 |
| IAM-UJ-013 | Rotate/revoke service credential | P03 |
| IAM-UJ-014 | Configure identity provider | P03 |
| IAM-UJ-015 | View/revoke sessions | P01 |

Design J01–15 must not be equated by numeric suffix with these restored IDs.
Known conceptual crosswalk: design J01→UJ001, J02→UJ010, J03/J12→UJ004,
J04→UJ005, J05→UJ006/007/008 as applicable, J06→UJ009, J07→UJ013,
J08→UJ014, J11→UJ002/003/010/011, J14→UJ011, J15→UJ012/013.
Design J09 denial recovery/J10 user discovery are cross-cutting journeys, not
replacements for original UJ009/UJ010. UJ015 must be explicitly tested through
Users Sessions even without a dedicated design journey. This crosswalk is
engineering traceability, not a renumbering or newly approved design.

## Restored design correction register

| ID | Exact correction direction | Implementation disposition |
|---|---|---|
| IAM-UX-001 | Independent provisioning outcomes | Memory per-operation receipt/reconciliation source implemented; durable integration pending |
| IAM-UX-002 | Shared product design tokens | Reuse existing product tokens, no global token change authorized |
| IAM-UX-003 | Authoritative backend capability mapping | No uncomposed API presented as operational |
| IAM-UX-004 | Original journey traceability | Original register restored above; execution coverage remains pending |
| IAM-UX-005 | Real authentication activation contracts | No simulated invitation/email/temporary-password/forced-change workflow |
| IAM-UX-006 | Consistent dialogs and side sheets | Existing Organization Dialog reused by Users UI; Owner interaction checks pending |
| IAM-UX-007 | RTL, dark mode, responsive and keyboard validation | Owner browser checks pending; no invented visual evidence |
| IAM-UX-008 | Precise identity and membership lifecycle semantics | Identity active/disabled retained; explicit membership suspended transition added; Memory integrated, durable migration/composition pending |

Preserve exactly six sidebar groups, 23 primary entries, `/users` and seven
internal sections. Authentication Providers is a Users subview. No synthetic
sessions, activity, permissions or provisioning results.
