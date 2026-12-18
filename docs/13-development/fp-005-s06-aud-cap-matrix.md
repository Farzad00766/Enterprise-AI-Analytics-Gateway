# FP005-S06 H04 AUD-CAP-01..12 acceptance matrix

Status: **SOURCE_AUTHORED_PENDING_OWNER_VALIDATION**. No operational execution
was performed by the agent. Missing Owner evidence is `NOT_EXECUTED`, never
`PASS`; formal acceptance is not issued.

| ID | Criterion | Source implementation | Migration objects | Unit/source contract | Actual PostgreSQL / negative controls | Required Owner evidence |
|---|---|---|---|---|---|---|
| AUD-CAP-01 | No permanent lifetime ceiling | `fp004_append_identity`/`fp005_append_management`/`fp005_append_execution_audit` no 4096 count; chain-state head | `audit.platform_chain_state`, chain lock/advance | `test_fp005_h04_capacity_architecture.py`; `test_s05_audit_persistence.py::test_h04...` | `test_fp005_post_capacity.py` management create at 4096 -> 4099 and 130 more -> 4229; historical failure test before migration | `final/clean-install-results.json`, `capacity/capacity-migration-validation-results.json` |
| AUD-CAP-02 | Bounded deterministic pagination | `platform_history.py`; SQL bound/page max 64; stable `p_upper`; keyset `sequence > after` | `fp005_platform_history_bound/page`; partial index | boundary/invalid page/meta tests in H04 test | post test page 0/64, limit 65 -> 23514, after>upper -> 23514, empty tail, wrong isolation/role -> 42501 | `capacity/capacity-migration-validation-results.json`, `final/clean-install-results.json` |
| AUD-CAP-03 | Incremental full verification | genesis-to-bound incremental verifier; bounded one-page memory; digest/chain/representation checks | authoritative bound = chain state vs latest canonical event | tamper tests digest/previous/sequence/duplicate/empty/boundary; continuation test | post test full 4096 then 4229 chain verified through SQL pages | `capacity/capacity-migration-validation-results.json` |
| AUD-CAP-04 | Authoritative chain head | `SELECT ... FOR UPDATE` chain-state row; conditional advance rejects stale head `40001`; advisory lock retained | `fp005_platform_chain_lock/advance`; no GUC authority | H04 SQL contract test; management/identity mocking | historical/post capacity tests; CAP-16 serialization test in `tests/eng_lab` | `capacity/capacity-migration-validation-results.json`, `final/clean-install-results.json` |
| AUD-CAP-05 | Atomic append | approval/intent consumption, business mutation, audit insert, outbox insert, chain advance in one transaction; rollback on any failure | `audit.events/outbox`, `platform_chain_state` same tx | S05/S06 source tests; `test_s06_management_execution_source.py` | historical 4096 rejection rolls back every effect; CAP-15/18 live tests | `final/clean-install-results.json`, `capacity/historical-capacity-results.json` |
| AUD-CAP-06 | Identity/Management compatibility | evolved Identity bounded contract + explicit FP004 legacy; Management SQL helper reads chain head; shared canonical format | `fp004_append_identity`, `fp005_append_management`, `fp005_append_execution_audit` | `test_s06_audit_interoperability.py`, H04 profile mismatch test | eng lab CAP-14/CAP-20 and security affirmative/negative tests | `final/clean-install-results.json` |
| AUD-CAP-07 | Historical preservation | no event/outbox/digest rewrite; chain state initialized from existing head; adapter/retained harness prefix hash compare | new objects only + `CREATE OR REPLACE` functions; no DELETE/TRUNCATE/UPDATE audit rows | SQL invariant test; adapter hash test | capacity migration evidence snapshot; retained migration evidence snapshot; FP004 isolated schema preserves 4096 APIs | `retained/retained-migration-results.json`, `capacity/capacity-migration-results.json`, `capacity/capacity-migration-validation-results.json` |
| AUD-CAP-08 | Concurrency | state row lock/EPQ semantics; stale snapshot 40001; serialization/conflict/unknown outcome handling preserved | chain lock/advance; existing execution/guard functions preserved | H04 contract tests; CAP-16/CAP-17/18 source tests | eng lab CAP-16 concurrency and production retry/rollback behavior | `final/clean-install-results.json` |
| AUD-CAP-09 | Fail-closed resource/integrity failure | page outbox integrity raises 23514; verifier raises PlatformHistoryError; transaction rollback; no host disk exhaustion attempt | outbox validation in page function; hash-chain checks | tamper/outbox contract tests | post test rollback-only missing-outbox injection -> 23514 (no destructive disk/host exhaustion; documented limitation) | `capacity/capacity-migration-validation-results.json` |
| AUD-CAP-10 | Beyond 4096 | state chain and lock support unbounded logical count; no lifetime counter | platform functions/state | H04 test; historical overflow test replaced by post test | post test actual management create crossing 4096 and Identity events to 4229 | `capacity/capacity-migration-validation-results.json` |
| AUD-CAP-11 | Bounded memory | incremental verifier keeps scalar state + one page (<=64), no accumulated records/sets; tests call pages individually | page limit 64 | H04 multi-page/tamper tests; source review | post test page traversal and bounded verifier; no full-history replacement API | `capacity/capacity-migration-validation-results.json`, static review |
| AUD-CAP-12 | Organization backpressure preservation | `audit.append_event` org `>=1024` undelivered rule unchanged; ack only release; recover only expired claims; quarantine/claimed consume | existing s06_001 org functions unchanged | source contract test `test_fp005_capacity_contract.py` | capacity org test: 1023 then 1024 accepted, next 53000, replay 23505, expired recover no release, quarantine consumed, ack releases 1, next accepted | `capacity/organization-capacity-results.json` |

## CAP-01..20 mapping

`docs/13-development/fp-005-s06-cap-validation-matrix.md` retains CAP-01..20
and maps CAP-19 to the isolated historical/post/organization capacity evidence
plus retained-lab repetition. Existing CAP-01..18/20 source and live tests
remain the capability evidence set; historical Owner results remain historical
and are not relabeled as execution against `fp005_008`.

## Organization 1024 boundary finding (H04)

Authoritative SQL in `s06_001_audit.sql` rejects when existing non-acked count
`>= 1024`, before insert. Therefore maximum accepted undelivered records is
**1024** and the next append (which would produce 1025 undelivered) is rejected
with SQLSTATE `53000`. The H03 source test comment/expectation that the 1024th
append is rejected at 1023 pending was an off-by-one test defect; H04 source
tests now assert 1024 accepted and the following append rejected. No production
capacity semantic was redefined.

## Limitations

- No platform claim/ack/quarantine/recovery lifecycle was added; platform
  outbox rows remain mandatory pending obligations validated by the page reader.
- Physical storage growth/retention/archival remains operational and deferred
  to a separately governed package (S06-AD-063); no unlimited storage claim.
- `audit_history.py` 4096 organization delivery integrity bound is a separate
  organization-scoped contract and was not changed.
- All actual PostgreSQL outcomes remain pending Owner execution.
