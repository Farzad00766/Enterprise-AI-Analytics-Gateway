# Technical validation plan

Status: planned non-production PoCs. None of the product PoCs below has executed. Documentation/schema/OpenAPI checks are separate evidence and cannot close runtime issues. Use synthetic fixtures, isolated resources and approved dependencies; never run untrusted plugins outside an approved boundary.

## Phase-classified PoC specifications

| ID / phase | Question and inputs | Procedure / measured evidence | Pass condition / issue |
|---|---|---|---|
| POC-01 / Phase 1 dependencies | Python/Node/framework/driver versions, OS/container architectures, exact artifacts | Resolve locked backend/frontend sets in clean named environments; pip/npm integrity/check, import/build/static tests, wheel/browser/image offline chain, SBOM/notices/advisory review | Reproducible approved matrix and no unresolved incompatible pin; VAL-001/002 |
| POC-02 / Phase 1 isolation | Dedicated PostgreSQL roles, two organizations/workspaces, pooled sessions | RLS/predicates with missing/foreign context; alternate tenants on same connection, rollback/cancel/owner/BYPASSRLS attempts and worker reuse | No cross-scope result/effect or privileged runtime DB role; VAL-006/002 |
| POC-03 / Phase 1 transaction | Bootstrap, last-admin, membership/idempotency and audit races | Parallel transactions under candidate isolation/locking, retry serialization failures, inject crash/conflict before commit | At most one allowed transition, no orphan/missing audit intent, bounded retry; VAL-015/016/017 |
| POC-04 / Phase 1 SQLAlchemy | Candidate ORM/driver versions and context repositories | Scoped unit of work, transaction-local context, pool reset, async cancellation, typed error/redaction and rollback | Repository/role isolation and driver state preserved without domain ORM types; VAL-002/006 |
| POC-05 / Phase 1 Alembic | Context-owned migration topology and restore fixtures | Expand/contract upgrades, incompatible version preflight, transactional failure and restore/rollback rehearsal | Ordered reversible/recoverable schema evolution without implicit destructive cascade; VAL-002/014/015 |
| POC-06 / Phase 1 authentication | Local login/session/bootstrap design and approved library candidates | Password hash calibration/versioning, one-use bootstrap race/replay/expiry, refresh/session revoke, rate/brute-force and offline recovery | No default/permanent bootstrap credential and no unauthorized successful authentication; VAL-016/013/017 |
| POC-07 / Phase 1 OIDC | Approved test issuer/client and local principal mapping | Signature/issuer/audience/state/nonce/PKCE, claim substitution, external group mapping, key rollover and IdP outage | External claims never self-grant app permissions; local offline recovery remains operable; VAL-016 |
| POC-08 / Phase 1 policy abstraction | Typed PDP request/response and candidate basic evaluator/OPA | Type/null/missing attributes, combining, role/scope, policy epoch and adapter parity | Product contract unchanged across evaluators; every non-allow fails closed; VAL-006 |
| POC-09 / Phase 1 core; Phase 4 data PEPs | Mandatory obligations and all enforcement boundaries | Unknown category/version, unsupported obligation, concurrent policy updates, stale context, mid-run revoke, cache reuse, restricted-column derivation and destination denial | No REST/MCP/query/pipeline/AI/BI bypass; Phase 1 subset first, analytical PEPs before enabling each path; VAL-006 |
| POC-10 / Phase 1 secrets | Candidate provider/broker, synthetic material and key custody | Bootstrap/encrypt/resolve audience/expiry, tenant isolation, rotate/revoke, outage, canary logs/errors and key-aware recovery | No real material admitted until safe access/recovery proven; VAL-013 |
| POC-11 / Phase 1 audit | Transactional intent, append store, integrity keys and retention policy | Storage/transport outage, full queue/spool, duplicate/reorder, crash after intent, tamper and recovery | Protected effects fail closed without mandatory evidence; idempotent audited recovery; VAL-017 |
| POC-12 / Phase 2/4 SQL AST | PostgreSQL, T-SQL and Oracle corpus with policy obligations | Per-dialect parse/AST/rewrite/injection/function/file/network/database-link adversarial matrix below | Deny any shape whose required policy cannot be guaranteed; VAL-004 |
| POC-13 / Phase 2/4 native SQL | Approved read-only accounts and source fixtures | Bind types/parameters, safe pushdown, cancellation/deadline/row-byte/quota, source schema drift and output masks | No operational mutation or ungoverned source/result path; VAL-004/009 |
| POC-14 / Phase 3/4 semantic compiler | Logical types, banking grain fixture and typed metric DAG | Validate mapping/types/joins/cycles, compare expected aggregates, infer decimal/unit/null, cross-source deny matrix | Correct grain-safe 300 deposit sum, reject unsafe 400 join sum/ambiguous path/unsupported conversion; VAL-004/005/006 |
| POC-15 / Phase 4 optional adapter | DuckDB/Arrow candidate versions and decimal/temporal fixtures | Round-trip type/null/precision/zone, memory/copy/cancel, disallow extensions/file/network without explicit capability | Exact supported capability matrix; no silent precision loss or local-data-copy permission bypass; VAL-002/005 |
| POC-16 / Phase 5 MCP | Selected specification, official Python SDK, named client/transport/auth version | Initialization/session/capabilities, filtered tools, typed inputs/result/errors, consumer identity and token/session replay across logical endpoints | Evidence per named client/version; hidden/inaccessible tool never disclosed/invoked; VAL-003/006 |
| POC-17 / Before executable extensions | Process/restricted container/WASM candidates and hostile synthetic module | File/network/secret/process denial, CPU/memory/time/disk cap, signature/digest, tenant reuse, forced kill and breakout attempt | Capability enforcement proven beyond manifest; no untrusted host execution; VAL-007 |
| POC-18 / Air-gap packaging | Signed locked artifacts, local identity/secrets and optional local model | Deny all external egress/DNS, install/start/upgrade/rollback, rotate/recover, offline driver/browser/extension distribution | No required activation/telemetry/download; actual install/upgrade recorded; VAL-012/013/016 |
| POC-19 / P1 BI | Named consumer/version/protocol/mode and identity/dataset fixtures | Live/extract/refresh/schema/metric/downstream-cache tests, source/output/export policy and revocation | No compatibility claim without evidence; BI stays P1; VAL-008 |

Each PoC records fixture digests, exact environment/version, commands, actual results/skips, sanitized logs, expected/actual behavior, reviewer and residual risk. Spike code, if authorized later, lives outside production apps and cannot enable a failed capability. Gate A needs only its Phase 1-critical decisions/evidence, not every future PoC.

## Dependency reproducibility and license evidence

Create exact direct/transitive Python and frontend locks with integrity hashes from approved artifacts and version-controlled constraints; choose lock manager through review rather than silently adopting one. Record Python/Node/build/driver/OS/CPU ABI/container digest matrix; distinguish runtime/package compatibility from tested support. Clean build must not resolve latest transitives. Upgrades regenerate reviewed locks/SBOM/notices, run compatibility/security/rollback tests and document advisory disposition. A version pin alone is not a trusted artifact hash.

For every artifact collect upstream license text at exact tag/wheel/tarball/image layer, verified metadata, transitive licenses, attribution, redistribution/commercial restrictions, bundled client library terms and offline notices. Include npm/generated UI components, browser binaries, drivers, containers/base images and extension artifacts. Generate SPDX or CycloneDX SBOM plus THIRD-PARTY-NOTICES as release outputs once actual product dependencies exist. Authorized engineering/legal reviewers approve obligations; metadata is a fact source, not a legal conclusion. VAL-001 remains open even if a package metadata license field is present.

## Per-dialect SQL validation matrix

All cells are **Unverified / disabled until demonstrated**, not a list of supported production operations.

| Test dimension | PostgreSQL | Microsoft SQL Server / T-SQL | Oracle Database |
|---|---|---|---|
| Parse/AST/rewrite | CTEs/views/subqueries/functions/aliases | TOP/CTE/identifier quoting/vendor AST | ROWNUM/fetch/quoted identifiers/vendor AST |
| Binding/types | Driver native typed placeholders | Named/positional driver binding | Bind variable names, NUMBER/date/timestamp behavior |
| Read-only enforcement | Restricted account/session and function rights | Restricted account/DB role and function rights | Restricted account/object/procedure rights |
| Unsafe effects | Side-effecting UDF, COPY/file/network/extension paths | Stored proc, OPENROWSET/linked server/file/network escape | Procedures/functions, database links, UTL/file/network escape |
| Cancellation/limits | Cancel/deadline/result rows+bytes/transaction cleanup | Driver cancel/server timeout/result bounds | Driver break/cancel/deadline/result bounds |
| Row/column policy | Nested aliases/joins/aggregate/inference/masks | Same shapes with dialect-specific rewriting | Same shapes with dialect-specific rewriting |
| Logical types | Decimal/range/null/timezone/collation round trip | Same plus bit/Unicode/datetimeoffset | Same plus NUMBER scale/DATE includes time |

Do not enable the adapter if AST/policy enforcement, source read-only behavior or safe cancellation cannot be established. Reject unsupported SQL rather than claiming generic parser support.

## Cross-source capability matrix

No cross-source combination is currently validated. Native single-source pushdown is the initial route; multi-source execution requires explicit capability and transfer permission.

| Operation / concern | Proposed safe prerequisite | Reject when |
|---|---|---|
| Projection/filter | Authorized typed columns/predicates applied before transfer | Restrictions cannot be pushed/enforced or data movement unauthorized |
| Join | Compatible keys, explicit path/cardinality/grain and approved location | Fan-out/ambiguity, type/precision/collation mismatch or inaccessible bridge |
| Aggregation | Correct grain, exact numeric result type and classification/inference rules | Measures multiply or precision/aggregation semantics differ |
| Sort/page | Explicit null/order/collation and stable snapshot | Source/intermediate ordering cannot preserve consistent page semantics |
| Decimal/integer | Lossless supported range/scale | Float downgrade/overflow or unsupported decimal engine capacity |
| Temporal | Explicit timezone/calendar/precision and DST conversion | Naive/unknown zone or mismatched business period |
| Transfer/temp storage | Independent copy/cache/materialize permission, locality, encryption, quotas and cleanup | Any source or destination denies, no scoped sandbox/storage, or quotas insufficient |
| Materialization/result | Explicit storage/export rights, retention and current output policy | Source read grant is the only permission or data classification disallows copy |

## BI compatibility validation matrix

| Consumer | Version / protocol / mode | Authentication and propagation | Dataset / metric / live / extraction / refresh / cache / export | Evidence |
|---|---|---|---|---|
| Power BI | TBD; REST/OData/SQL/ODBC candidates | TBD tested user/service mapping | Each capability separately tested, not inferred from CSV | Missing |
| Tableau | TBD; REST/SQL/JDBC/ODBC candidates | TBD tested user/service mapping | Native semantic integration distinct from calculated metrics/datasets | Missing |
| Superset / Metabase | TBD; supported SQL/REST adapter candidate | TBD | Live and imported/cached behavior must preserve independent export rights | Missing |
| Qlik Sense / Excel | TBD; REST/file/OData/driver candidate | TBD | Extraction/refresh/cache and downstream data retention reviewed | Missing |

For each chosen product/version record protocol, connection mode, schema/type/metric mappings, identity propagation, live query, extraction, scheduled refresh, downstream caching and export/destination authorization with actual evidence. No named support claim is established by this matrix.

## Plugin candidate comparison

Separate OS processes isolate crashes but require OS identity/ACL/seccomp-equivalent controls to restrict files, network and process creation. Restricted containers add mounts/capabilities/namespaces/cgroups or platform equivalent, but share kernel attack surface and require hardened host/runtime. WASM can constrain imports/memory but library/driver ABI and analytical workload fit are unverified. All need brokered source handles, integrity/signature trust, tenant-scoped artifacts, quotas and emergency termination. A capability manifest is not enforcement; do not execute an untrusted fixture before the environment itself is approved.
