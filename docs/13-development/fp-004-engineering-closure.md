# FP-004 final controlled engineering closure

Current engineering disposition: **OWNER ENGINEERING ACCEPTED**,
[formal record](fp-004-owner-engineering-acceptance.md);
publication **PENDING_OWNER_PUBLICATION**. Pending acceptance language below
is the retained pre-approval closure, not current disposition.

Status: **EAAG-FP-004_IMPLEMENTED_PENDING_OWNER_ACCEPTANCE**.
Owner approval and visual acceptance are separate and have not been fabricated.
Gate A BLOCKED; Production DISABLED. No FP-005, staging, commit or push.

## Evidence keys and scope

- **T**: [actual test runs](../fp004-postgresql-validation-results.json):
  81 FP004 + 13 runtime unit + 6 runtime socket tests = **100**, not 100 SQL tests.
  Exact IDs and retained output SHA256 bindings are included. Async unittest debug
  messages separated two `ok` lines from IDs; the evidence parser was corrected
  without rerunning tests or altering logs.
- **H**: [actual HTTP and durability](../fp004-durability-results.json), all checks
  true; no browser. Existing live session actually returned 200 after each restart;
  previously revoked session returned 401. Same container, volume and cluster,
  no database recreation or bootstrap replay. Prefix of 276 Audit records retained.
- **S**: [architecture/security/migration/reuse](fp-004-postgresql-executed.md).
- **P**: [final publication bindings](../fp004-publication-candidate.json);
  SHA256 in detached `docs/fp004-publication-candidate.sha256`.
- **F**: prior 138 frontend tests/11 files, builds and bundle evidence reused;
  frontend/source/screenshots unchanged. No new visual acceptance inferred.

Actual final log checks: `resume-final-tests-03.txt`, `resume-runtime-unit.txt`,
`resume-runtime-http.txt`, `resume-quality-final-02.txt`,
`resume-architecture.txt`, `resume-foundation.txt` under excluded local log storage.
Successful engineering tests were not repeated during documentation closure.
Foundation reruns after documentation changes are docs/draft-contract checks only.

## B01–B05 final disposition

| Blocker | Final implementation / invariants | Executed evidence | Disposition |
|---|---|---|---|
| B01 | `fp004_001_platform_identity_audit.sql`: canonical existing events/outbox platform partition; no dummy org; NOLOGIN writer, closed Identity capability, organization isolation unchanged | T: canonical history/direct denial, organization Audit/RLS and forbidden action tests; H Audit durability | RESOLVED in controlled scope |
| B02 | `fp004_identity.CanonicalIdentityTransaction.stage_audit` on accepted Identity physical connection/installation lock; `fp004_002` outbox-integrity guard; admission/denial commits survive failed auth | T: failed Audit issuance/revoke, SQL failure, bootstrap rollback before successful initial bootstrap, missing outbox rollback-only fault, session insert rollback/concurrency | RESOLVED in controlled scope |
| B03 | `fp004_target.FP004TargetVerifier`: endpoint/database/marker/17.7/revision/role/capability owner/search_path/PUBLIC/RLS/no-direct-table-grants; historical verifier preserved | protected verify stage; T actual wrong-role/marker/revision, probe wrong database, H outage/no fallback | RESOLVED; wrong historical databases never connected |
| B04 | `LocalIdentityService.current_account`, `_validate_on`, PrincipalSelfAuthorization; one transaction lifecycle/Policy/Audit; no HTTP Memory lock | T PortOnlyStore/deny/rollback and SQL shared self contract; H me after restart | RESOLVED |
| B05 | Memory fixed-window reserve and protected initial subject match SQL; ordinary synthetic disable tests | T shared contracts, boundary/concurrent throttle, credential change, initial subject guard; H persistent throttle/revocation | RESOLVED |

Platform append is deliberately reusable only for the closed Identity actions;
future platform operations reuse canonical contracts but require their own
reviewed action/capability extension. This is not unrestricted platform Audit
access or FP007 completion.

## Final A01–A45 matrix

PASS means bounded controlled engineering only, not production/global VAL closure.
Every row names source and actual evidence; no N/A exemptions.

| ID | Result | Implementation / executed support / scope limitation |
|---|---|---|
| A01 | PASS | D01 decision + identity_profiles/runtime; T both profiles and H |
| A02 | PASS | ControlledStore/LocalIdentityService; T MemoryContracts and H memory |
| A03 | PASS | fp004_configuration/CanonicalIdentityStore; protected verify + H SQL startup |
| A04 | PASS | accepted Identity SQL/bootstrap/grant reused with verifier hook; S, T SQL contracts |
| A05 | PASS | LocalIdentityService shared across both stores; T equivalent contracts |
| A06 | PASS | one service/Argon2/OpaqueTokens; source + T real auth |
| A07 | PASS | fp004_001 canonical platform partition; T canonical history, H durable prefix |
| A08 | PASS | historical organization functions unchanged; T actual organization Audit/RLS separation |
| A09 | PASS | stage_audit on Identity connection; T failed mandatory Audit/session insert rollback |
| A10 | PASS | fp004_target exact verifier; actual protected verify and SQL tests |
| A11 | PASS | wrong marker/role/revision actual tests; wrong database endpoint probes, no forbidden-target access |
| A12 | PASS | current_account transaction/Policy port; T PortOnlyStore and SQL self |
| A13 | PASS | fixed-window reserve both stores; T shared boundary/concurrency + H throttle |
| A14 | PASS | Memory guard + SQL accepted trigger/adapter guard; T ordinary disable/initial protection |
| A15 | PASS | actual SQL service authentication and H postgresql real login |
| A16 | PASS | T wrong/unknown/disabled/throttled; H sanitized wrong password |
| A17 | PASS | accepted SQL session storage/opaque token; T auth and H cookie attributes |
| A18 | PASS | shared _validate_on; T session lifecycle; H current account |
| A19 | PASS | T absolute/idle/revoked; H actual HTTP expired and revoked |
| A20 | PASS | shared logout; H actual persistent logout/deletion/old cookie denial |
| A21 | PASS | ReferenceEvaluator principal-self port; T policy denies/rollback + SQL self; no tenant authority |
| A22 | PASS | canonical SQL events/outbox; T history and H retained Audit prefix |
| A23 | PASS | Argon2 verifier/digest storage, secret-free DTO/log design; T/H no plaintext/body disclosure |
| A24 | PASS | restricted eaag_s03_identity, NOLOGIN writer capabilities; actual verifier/direct denial tests |
| A25 | PASS | actual org scoped reader sees only own test event, no platform; T RLS test |
| A26 | PASS | T actual SQL failures, bootstrap/session/revoke rollback and concurrency |
| A27 | PASS | T Memory/ASGI/profile tests; current 81-run includes them |
| A28 | PASS | T PostgreSQLContracts explicitly executed, not skipped |
| A29 | PASS | H actual socket Memory/PostgreSQL CSRF/Origin/cookie/bounds/auth |
| A30 | PASS | H existing session/me and account after app PID replacement |
| A31 | PASS | H existing credentials authenticate after app restart |
| A32 | PASS | H original 276-record prefix preserved through both restarts |
| A33 | PASS | H original cluster/container/volume reverified after DB restart |
| A34 | PASS | H valid session 200 after each restart; live/active/version rules retained |
| A35 | PASS | H throttle and revoked old session persist through both restarts |
| A36 | PASS | T bootstrap no rearm + initial rollback; H remains closed without rebootstrap |
| A37 | PASS | T profile negatives + H outage readiness/auth 503, no fallback |
| A38 | PASS | 13 runtime unit + 6 socket regressions; T shared admission and deadline tests |
| A39 | PASS | F preserved byte bindings, no frontend changes/rebuild/visual review |
| A40 | PASS | T/H/Ruff/109-module architecture/Foundation; no production readiness implication |
| A41 | PASS | initial/final 884 protected + 18 excluded byte bindings; metadata only for historical Docker |
| A42 | PASS | this closure + S + Owner guide; old reports explicitly historical |
| A43 | PASS | P exact proposal and detached hash; publication still Owner-operated |
| A44 | PASS | Gate A remains BLOCKED in code/docs/runtime |
| A45 | PASS | Production remains DISABLED; production profile rejected |

**PASS 45; FAIL 0; BLOCKED 0; NOT APPLICABLE 0.**

## Limitations retained

Local HTTP non-Secure cookie exception; synthetic offline blocklist; no production
secret backend or external Audit delivery; bounded 4096-event platform partition;
plain SHA256 integrity is not malicious-DB-admin resistance; no restart recovery/
SLO/production validation. Psycopg binary libpq 16.4/CVE-2025-1094 caveat remains
explicit in S; UTF8/bound-query path does not use the advisory's quoting-to-psql
pattern. No blanket binary advisory clearance or redistribution approval.

Historical failed migration attempts, recovered SQL disable mapping failure and
Ruff failures remain in stage history/log bindings; no early populations are added
to the final count. Historical database contents intentionally were not read.
