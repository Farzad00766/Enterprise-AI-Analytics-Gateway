# FP005 resumed implementation — executable Memory/HTTP increment

Status **EAAG-FP-005_IN_PROGRESS**, not a completed integrated package.
This supersedes only the implementation/test checkpoint in the earlier FP005
closure. Accepted FP004 historical evidence is unchanged.

## Verified continuation

Before modification: main, HEAD `c6b2561f1adb30ed80b343beecd31d7f393eeef4`,
tree `fd90f79eb30da2d617e1cd8d250c1c5d3a26bb76`, empty staged index.
The existing candidate matched SHA256
`99f64e948d7f4b2f8a8737552a876689f1455c7fb5cf42faea4e5636cbd0a5ea`.
The original `.tools/fp005/initial-execution.json` is retained.

## Explicit additional Owner transport decision

FP005-HTTP-01 **OWNER_APPROVED** through the explicit answer
“Path محدود /api/v1”: the same opaque `eaag_controlled_session` cookie may use
Path `/api/v1`. HttpOnly, SameSite Strict, Origin, mutation CSRF and no-store
remain. The FP005 composition deletes the old `/api/v1/auth` cookie on login
and logout; no second authentication cookie and no JavaScript token storage.
FP004 standalone composition retains its accepted narrow path.

## Implemented code, not just an assessment

- SEC01 coordinator under application `coordination/initial_administration.py`;
  explicit operator-selected active subject, actor platform create permission,
  exact organization and independent default-workspace memberships and roles.
  Existing Governance `assemble_candidates`, Role/RoleAssignment and canonical
  Organization/Workspace membership models are used. No parallel RBAC.
- A selected administrator different from the creator works. Policy evaluates
  staged candidate facts without fabricating that administrator's session.
  The bootstrap role remains **only** organization.create.
- Shared application management coordinator: read, filtered discovery, create,
  rename, suspend/reactivate and explicit active-context discovery.
- Current Identity validation on the request transaction, canonical ContextResolver
  management-projection extension, existing ReferenceEvaluator management actions.
  This bounded recovery projection is **not** an active query/execution context.
- Canonical Memory Audit atomic batch append, maximum 16 events per batch and
  unchanged configured capacity 4096. New organization/default/initial-admin
  workflow stages **three distinct events**, not a collapsed dummy event.
  Mutations publish after successful canonical batch commit under owning locks.
  Policy denials use canonical platform security-denial events, no dummy tenant.
- Real closed HTTP binding in `organization_runtime.py` and matching
  `controlled-organizations.yaml`: canonical organization routes and
  `/api/v1/workspaces/{workspaceId}`. Workspace owner is resolved server-side.
  Host/Origin/CSRF, duplicate JSON/header checks, bounded bodies/pages, no-store,
  revision conflicts, sanitized errors and no delete endpoint.
- Lazy React management pages with real API client, existing Shared Data Grid,
  existing shell/session/branding, EN/FA labels, tokens, no mock fallback.
  Route/session remounts discard prior scoped rows/forms and abort stale requests.
  Create, details, name edit, lifecycle, scoped selectors and current selection
  presentation are present. No FP006 screens.
- Explicit interactive Memory launcher with separate initial-admin approval;
  requesting PostgreSQL fails closed instead of silently constructing Memory.

## Source boundary review

Cross-context coordinators were placed under application coordination rather
than granting organization code access to Identity/Governance internals.
Context and Policy consume immutable public contracts, not cross-context tables.
The persistence composition's narrow imports of existing creation/candidate/
Context facades are enumerated only for `memory_management`; architecture checks
are not globally disabled. No dependency added, installed or upgraded.
Domain remains standard-library-only; no Oracle AI/provider dependency.

## Actual executed validation

Commands ran from repository root with PYTHONPATH covering host/domain/
application/identity-adapters/policy-engine/persistence `src` directories.

| Command | Actual result | Local retained log |
|---|---|---|
| `.venv-fp004/Scripts/python.exe -B -m unittest discover -s tests/fp005 -p 'test_*.py' -v` | 43 PASS | `.tools/fp005/criteria-tests.txt` |
| `... -m unittest discover -s tests/fp004 -p 'test_*.py' -v` | 62 PASS, **19 SKIPPED** of 81 collected | `.tools/fp005/resume-fp004-regression.txt` |
| `... -m unittest discover -s tests/unit -p 'test_application_runtime.py' -v` | 13 PASS | `.tools/fp005/resume-runtime-unit.txt` |
| `... -m unittest discover -s tests/integration/runtime -p 'test_runtime_http.py' -v` | 6 PASS, real sockets | `.tools/fp005/resume-runtime-wire.txt` |
| `scripts/fp003-node.ps1 -Task test` | 146 PASS / 12 suites, including 8 new mocked-network component/client tests | `.tools/fp005/resume-frontend-tests-02.txt` |
| `scripts/fp003-node.ps1 -Task typecheck` | PASS | `.tools/fp005/resume-typecheck.txt` |
| `scripts/fp003-node.ps1 -Task build` | PASS, final frontend source | `.tools/fp005/resume-frontend-build-final.txt` |
| `scripts/fp003-node.ps1 -Task build:studio` | PASS, separate studio-dist | `.tools/fp005/resume-studio-build.txt` |
| `... -m unittest discover -s tests/unit -p 'test_isolated_creation.py' -v` | 31 PASS rerun | `.tools/fp005/resume-creation-regression.txt` |
| `scripts/check_import_boundaries.py` | 114 modules, zero violations at latest execution | `.tools/fp005/resume-architecture.txt` |
| Foundation with `--require-jsonschema --require-openapi --output docs/fp005-foundation-results.json` | PASS after contract metadata/example recovery | `.tools/fp005/resume-foundation-02.txt` |

FP005's 42 tests include the original 9, **not** 42+9. One FP005 test uses an
actual loopback HTTP socket, three use actual ASGI composition. Others distinguish
fake-port orchestration from real Identity/Argon2/Policy/canonical Memory evidence.
Failure injection patches failing participant methods, not a fake successful
administrator/Policy grant. SEC01 phase failures, inconsistent actual staged roles,
canonical Audit failure, concurrent revision race, revoked/expired sessions,
independent workspace grants, parent/child suspension and exhaustion are covered.
The 31 isolated-creation tests were also rerun successfully.
Previously reported FP004 SQL successes are not rerun by these commands.
The current successful non-duplicated total is **301**: 155 Python tests plus
146 frontend tests. The 19 skipped FP004 tests are excluded. The earlier 40-test
checkpoint overlaps and is not added again. SQL tests remain unexecuted.
Settings implementation tests and frontend typecheck/tests passed after the
last resumed run; Foundation passed after OpenAPI example correction.

Recovered failures: original missing PYTHONPATH log retained; new initial Ruff/
architecture issues corrected; first new-contract Foundation run failed required
metadata/examples (`resume-foundation.txt`), corrected run passed. No failure
history was converted into an earlier successful execution.

## Actual Audit capacity evidence

Memory configured pending bound: **4096**, unchanged. The actual synthetic
capacity test fills the canonical writer to **4094 committed/pending events**,
then attempts the three-event create workflow with two slots remaining.
It rejects before publishing any Audit prefix, organization, workspace, role or
membership. No purge/truncate/limit increase. Separate synthetic test instances
are discarded normally; no retained history is altered.

One successful organization/default/SEC01 workflow requires three events:
platform organization.create, owning-organization workspace.create and
owning-organization initial-administration. Other mutations need one event;
current Policy denial needs one platform authorization-denied event.
Browser pre-validation and Identity operations can add their own events.
This Memory writer uses one controlled partition across canonical scopes;
its pending bound is **not** a measurement of SQL platform-only consumption.
Actual FP005 SQL consumption/remaining capacity and validation budget are
unavailable because there is no authorized/provisioned FP005 SQL target.
A38 must not become full PASS from this Memory-only boundary test.

## Still incomplete — do not describe as protected-validation-only

1. PostgreSQL business/SEC01/Audit capabilities, capability migrations, verifier,
   provisioning harness and runtime composition are **not implemented**.
   Existing accepted SQL capabilities are not general management capabilities;
   no direct-table shortcut or renamed historical verifier was used.
   Two source-only forward migrations now exist on the new target branch:
   `s072_001 -> fp005_000 -> fp005_001`. `fp005_000` invokes the unchanged
   canonical `fp004_001/002` SQL after positively checking the exact FP005
   database/marker/version/predecessor, because historical Python wrappers
   intentionally reject non-FP004 markers and must not be edited. `fp005_001`
   only extends the workspace_status constraint to include suspended; no grant/
   data rewrite/downgrade. Neither makes SQL runtime implemented.
   Owner-managed harness stages 01–05 and conditional 10–12 are prepared in
   `scripts/fp005_postgresql.py`; 06–09 fail closed until SQL runtime/capability
   source and validators exist. No Docker/DB command was executed.
   [Owner infrastructure handoff](fp-005-infrastructure-handoff.md).
2. No FP005 PostgreSQL operation, Docker operation, application process restart
   durability test or container restart has been executed. No inherited authority
   from FP004. The protected execution permission is still absent.
3. Organization settings and workspace settings updates are now implemented
   end-to-end in controlled Memory/HTTP/frontend with typed closed shapes and
   Policy compatibility facts. PostgreSQL persistence/runtime for settings is
   still incomplete with the SQL work below; no mass assignment is allowed.
4. No full raw Owner A01–A55 requirement text was found in the repository.
   The existing JSON contains only inherited criterion labels/outcomes. Do not
   invent requirement wording or infer 55 PASS from these tests.
5. No final Owner visual acceptance, no full browser-to-live-API end-to-end test,
   no complete runtime Studio-isolation audit after the new grid import,
   and no actual Memory application-process restart evidence yet.
6. Complete authoritative A01–A55 criteria register is now present and checked
   by `test_acceptance_register.py`; evidence remains incomplete for SQL/runtime.
7. General access administration remains FP006 NOT_STARTED. Newly created
   non-default workspaces do not gain inherited memberships; authorized explicit
   grant provisioning beyond SEC01 is not silently added.

Gate A BLOCKED; Production DISABLED. No Owner engineering acceptance, staging,
commit or push. No accepted FP004 target, historical/private configuration,
database, container or volume has been accessed by this resumed execution.
