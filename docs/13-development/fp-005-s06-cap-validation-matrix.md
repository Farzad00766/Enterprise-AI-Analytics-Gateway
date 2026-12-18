# FP005-S06 CAP-01..20 validation matrix

Status: **H04_SOURCE_IMPLEMENTED_PENDING_OWNER_VALIDATION**.
Not executed by agent. Prepared tests do not constitute live proof or acceptance.
H04 (S06-AD-058..065) adds scalable platform Audit/fp005_008, independent final
FP005/FP004 adapters and isolated capacity validation. CAP-19 organization
backlog contract is maximum 1024 accepted undelivered records (H03 test's
1023-boundary expectation was an off-by-one test defect; corrected source tests
expect 1024 accepted then next `53000`). Historical fp005_007 platform
exhaustion remains characterization evidence only, not desired fp005_008
behavior; see `docs/13-development/fp-005-s06-aud-cap-matrix.md` and
`docs/13-development/fp-005-s06-migration-adapter-equivalence.md`.
Owner-reported candidate `61f49952...`: catalog and manifest recovery PASS,
CAP repeatability 22/22 PASS with no teardown errors/manifests, Stage A focused
source 137 PASS and focused PostgreSQL capability 22 PASS; Stage A full lab
36 PASS / 5 FAIL in retained-lab security assumptions; Stage C NOT_EXECUTED.
The repaired security suite is run by the new SECURITY stage (focused once then
full Engineering Lab twice), followed by Stage A and Stage C, returning
sanitized separate evidence files. No migration or CAP assertion was weakened.

| CAP | Requirement | Prepared actual PostgreSQL test(s) |
|---|---|---|
| CAP-01 | Actual management login identity, profile and SERIALIZABLE execution boundary | `tests/eng_lab/test_fp005_lab_capability.py::test_CAP_01_02_03_management_profile_and_envelope` |
| CAP-02 | Bounded role properties, no membership/SET ROLE/direct protected tables | `::test_CAP_02_role_properties_and_no_direct_access` |
| CAP-03 | Effective privilege envelope and real readiness predicate | `::test_CAP_01_02_03_management_profile_and_envelope` |
| CAP-04 | Operator/management separation (no issue by management, no consume by operator) | `::test_CAP_04_05_operator_management_separation` |
| CAP-05 | Standalone consume, direct Audit append and direct mutation denied | `::test_CAP_05_standalone_bypass_denied` |
| CAP-06 | Issuance validates genuine session/actor/operator/subject authority | `::test_CAP_06_issuance_requires_genuine_authority` |
| CAP-07 | Approval + intent consumption, mutation and canonical Audit/outbox atomic | `::test_CAP_07_atomic_execution_and_replay_rejection` |
| CAP-08 | Actor/subject/operation/scope/policy/payload substitution rejected | `::test_CAP_08_substitution_rejected` |
| CAP-09 | WRONG isolation rejected for issuance and execution | `::test_CAP_09_wrong_isolation_rejected` |
| CAP-10 | Direct approval/intent/tenant/Audit table access denied | `::test_CAP_10_direct_protected_access_denied` |
| CAP-11 | Approval scope cannot cross target organization/workspace; workspace create/update lifecycle atomic | `::test_CAP_11_scope_boundary_and_payload_binding`; `::test_CAP_11b_workspace_create_update_atomic` |
| CAP-12 | Expired, revoked and replayed approvals fail closed | `::test_CAP_12_expired_revoked_replay_rejected` |
| CAP-13 | Coordinated writer guard and authoritative lifecycle guards preserved | `::test_CAP_13_coordinated_guard_and_lifecycle_preserved` |
| CAP-14 | Canonical Audit wire/chain interoperability and platform history | `::test_CAP_14_canonical_audit_interoperability` |
| CAP-15 | Failure after mutation/audit rolls back approval, intent and business state | `::test_CAP_15_rollback_atomicity` |
| CAP-16 | Concurrency/serialization conflict and stale revision fail closed | `::test_CAP_16_serialization_and_revision_conflict` |
| CAP-17 | Unknown commit outcome adapter handling: no retry, connection discarded | `tests/fp005/test_s06_management_runtime.py::test_CAP_17_unknown_commit_no_retry_and_invalidate`; `::test_CAP_17_indeterminate_commit_never_returns_business_success` |
| CAP-18 | Connection/pool cleanup and transaction reset after failure | `tests/fp005/test_s06_management_runtime.py::test_CAP_18_operation_failure_rolls_back_and_closes_cleanly` and `::test_CAP_18_rollback_failure_invalidates_and_closes_no_retry`; live `tests/eng_lab/test_fp005_lab_capability.py::test_CAP_18_live_rollback_leaves_clean_transaction` |
| CAP-19 | SEC-01 end-to-end and retained-lab repeatability; audit capacity/recovery remains covered by existing canonical Audit preservation checks without destructive exhaustion of the retained lab | `::test_CAP_19_sec01_end_to_end_and_repeatability` |
| CAP-20 | Ordinary Identity READ COMMITTED and S05/H01 interoperability preserved | `::test_CAP_20_ordinary_identity_and_interop_preserved`; `tests/eng_lab/test_fp005_lab_security.py` |

Retained-lab security/regression repairs prepared in
`tests/eng_lab/test_fp005_lab_security.py`: LAB-05 canonical-history-aware
SECURITY DEFINER append/rollback; LAB-11 controlled-fixture UNION alias repair;
R02 locked authoritative audit-head success/denied/unresolved branches, invalid
predicate rejection and explicit stale/incorrect-head `40001` rejection. No
absolute global row-count or empty-history assumption remains; all fixtures are
transaction rollback-only or exact manifest-owned cleanup. Owner-reported
candidate `d7e77e8d...`: focused security was 19 PASS / 1 FAIL (LAB-05 direct
`audit.outbox` SELECT as Identity correctly denied `42501`); the direct outbox
query is now an explicit savepoint-scoped negative assertion, while positive
outbox integrity is covered by authorized `audit.fp004_platform_history()`
validation in the same uncommitted transaction. Full lab/Stage A/C remain
pending for the repaired candidate.

The focused Stage A step executes only the capability source/contract and
`tests/eng_lab/test_fp005_lab_capability.py` first; the full lab suite runs after
it. Failure at any focused check stops before full Stage C.
