# Phase 01 Slice 07.2.1 — Audit attribution remediation

Slice 07.2.1 corrects the isolated candidate for SEC-OWNER-05 through SEC-OWNER-08. It adds
no migration revision and does not change any applied migration bytes. The actual PostgreSQL
capability adapter is composed with the real isolated policy broker in owner-only test code.
Offline tests exercise the same adapter contract using controlled transactions. PostgreSQL
migration, enforcement, concurrency and recovery remain unverified.

## Independent source review

| Finding and original location | Corrected behavior and source | Offline evidence | Required live evidence and disposition |
|---|---|---|---|
| SEC-R072-01, candidate SQL function ACLs | Correct the 27-argument identity of both append functions. Signature test parses declarations and references and checks nested forwarding. | `test_function_signatures_match_acl_references_and_nested_argument_types` | Resolve actual function ACLs and invocation. Corrected, live validation required. |
| SEC-R072-02, candidate SQL `workspace_owned` and `protected_append_v2` | Existing delivery-owner lock reads the block under FORCE RLS. Reader owner has a separate Workspace existence capability with scoped two-column access. Writer has nested EXECUTE only. | `test_bounded_ownership_and_integrity_capability_roles` and the [privilege matrix](slice-07-2-1-migration-and-privileges.md). | Validate exact ownership, RLS expressions, privileges, PUBLIC denial and absence of memberships. Corrected, live validation required. |
| SEC-R072-03, persistence `audit.py` | `PostgresAuditStore.admit` uses protected append and separately confirms committed event/sequence/digest. `terminal` is separate. Broker composition carries no dispatcher identity. | `test_protected_append_commits_before_independent_exact_confirmation`, `test_ambiguous_transaction_and_known_block_cannot_confirm` | Observe commit from an independent restricted connection before provider activity. Corrected, live validation required. |
| SEC-R072-04, reconstruction `_event_shape` and `_event_shape_v2` | Explicit aware-datetime and strict ISO paths canonicalize UTC only after validating projection fields. v1alpha1 serialization stays unchanged. | `test_relational_and_json_timestamps_reconstruct_both_versions` and historical canonical/hash regressions. | Confirm actual relational datetime and Workspace v2 round trip. Corrected, live validation required. |
| SEC-R072-05, broker probe/issue/redeem | Check current integrity independently after intent; consume before use and retain consumption after denial. Synthetic admission checks and confirms under one lock. | `test_block_after_confirmed_intent_burns_handle_before_provider`, `test_malformed_final_status_prevents_probe` | Exercise opposing independent connections and block after confirmed intent. Corrected, live validation required. |
| SEC-R072-06, reconstruction, history and scoped delivery | Version-aware Workspace remains inside the organization partition. Reviewed delivery follows earliest unresolved order, exact claim nonce and final lease readiness. Legacy worker stays restricted. | `test_mixed_history_delivers_exact_workspace_through_scoped_worker`, unsupported history and existing lease tests. | Live mixed history, delivery and acknowledgement. Corrected, live validation required. |
| SEC-R072-07, `SecretPolicyAuthority.authorize` | Protective-only policy entry repeats actual PDP and enforcement checks, tolerates failed policy recording and never performs a policy effect. Ordinary `revoke` routes through protective revocation. | `test_real_policy_audit_outage_allows_only_protective_revocation` | Owner-only test exercises broker against durable Audit during concurrent admission. Corrected, live validation required. |
| SEC-R072-08, `_revoke_local` and `_reconcile` | Verify exact binding before inactive state; capture transition time under lock. Retain both actors and scope, and distinguish confirmed rejection, uncertainty and buffer overflow. | `test_reconciliation_keeps_transition_time_and_closed_audit_outcome`, foreign, capacity and prior-consumption tests. | Crash recovery is outside the volatile reconciliation design. Corrected and offline verified for this boundary. |
| VAL-R072-01, contract inventory | Add dedicated v1alpha2 schema, two valid scopes, negative schema/role/scope/version fixtures, and ID-based schema regression coverage. Legacy schema unedited. | Mapped contract test and Foundation validation. | Schema does not prove authorization or actor inequality. Corrected and offline verified. |
| VAL-R072-02, candidate PostgreSQL tests | Preserve the six IDs, create real owned fixture scopes, and add durable broker, latch and readback scenarios. | Discovery and static source review only. | Execute reviewed owner stages. Corrected, live validation required. |
| VAL-R072-03, absent handoff script | Add executable staged harness with independent flags, predecessor/source bindings, catalog delta, old-column row projection and complete evidence. | `test_exact_consent_matrix_for_every_stage`, preflight/review dispatch and non-overwriting evidence tests. | Every live stage is pending. Corrected, live validation required. |
| QF-07-002, historical identity benchmark default | `test_identity_domain_passwords.py` writes to the historical default when the benchmark output override is absent. New runners set a fresh staged destination and verify historical bytes. | Failed-run/rerun guards and final historical hash verification. | The original overwrite process was not rerun. Corrected and offline verified. |

All migration and database privileges are detailed in the [privilege review](slice-07-2-1-migration-and-privileges.md).
The [owner-run sequence](slice-07-2-1-postgresql-handoff.md) preserves the baseline with row
commitments including original event columns, checks legacy actor columns remain NULL,
and compares the deliberate catalog delta instead of rediscovering a matching old digest.
See the [threat model delta](slice-07-2-1-threat-delta.md) for the residual race and trust boundaries.

The [pre-change inventory](../slice-07-2-1-prechange.json) records the exact 897 discovered
identifiers, including all 847 from Slice 07.1. The historical benchmark's working copy
matches its recorded SHA-256. Its Git blob uses LF where the working copy uses CRLF. A new
read-only archive replay reproduced the previously recorded archive and committed blob
hashes for all 17 discrepant source files. A byte comparison found only CRLF differences.
The original temporary extraction was unavailable. [Archive evidence](../slice-07-2-1-archive-reconciliation.json)

## Executed validation

| Check | Result |
|---|---|
| Regression and discovery | 706 offline tests passed with zero failures, errors or skips. Preserved all 897 immediate IDs and discovered 920 unique tests overall. The additions are 18 offline tests and five PostgreSQL candidates. All 214 PostgreSQL tests remain unexecuted. [Offline evidence](../slice-07-2-1-offline-candidate02.json) |
| Candidate quality | Import-boundary validation checked 99 modules with zero violations. Candidate lint, formatting and application type checks passed. Equivalent comparison reported no new diagnostics by file and rule. The current repository retains 64 historical lint diagnostics and 13 historical formatting findings. [Quality evidence](../slice-07-2-1-quality-candidate02.json) |
| Foundation contracts | Required JSON Schema and OpenAPI checks passed with zero warnings and errors, covering 26 schemas and 60 inventoried contracts. [Foundation evidence](../slice-07-2-1-foundation-candidate02-companion.json) |

Failed attempts remain available as separate evidence. They include a legacy Git process
override with an empty value, cross-schema references incompatible with the offline
validator, and candidate test/format defects. The corrected workflow explicitly passes
the restored child-process environment and uses a self-contained v1alpha2 schema.
The historical validation coverage document also contains pre-existing CRLF whitespace
findings on changed Slice 07.2 lines under raw `git diff --check`. Its bytes were preserved.

## Review disposition

P1-011 and P1-012 remain Partial. VAL-013 and VAL-017 remain Open. INT-R03 remains unresolved
for production. Gate A is Blocked and Production Runtime is Disabled. This package is
for architecture-owner review and controlled isolated validation after that review.
