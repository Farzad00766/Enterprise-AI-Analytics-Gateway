# FP005-S06-H04-R02 bootstrap contract and diagnostic closure

Status: **FP005-S06-H04-R02_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Validation-tooling ownership only; no domain aggregate/port/product contract
changed. Requirements: R02 sections 3–12, existing S06-AD-001..065 preserved.
Gate A BLOCKED; Production DISABLED; S07/S08/FP006 NOT_STARTED.
`FULL_SECURITY_A_C_REQUIRED`; no engineering acceptance or resume skip.

## Preserved Owner failure, not agent execution

Candidate `3772c73b147238ad2d929ac40cea21b4a386a97779d39602b97e227453ff1a75`:
candidate integrity PASS; interpreter pinned, Python 3.12.10 and child interpreter
consistency PASS; bootstrap preflight FAIL / native exit 1 / TypeError.
RetainedMigrationPreflight and fp005_008 NOT_EXECUTED. No DB/Docker/migration
operation. The independently printed `ALL PREFLIGHT PHASES PASSED` is invalid
evidence. Exact supplied fields are preserved in
`docs/fp005-s06-h04-r01-failed-owner-evidence.json`. The original candidate is
preserved byte-for-byte in `docs/fp005-s06-h04-r02-starting-candidate.json`.
R01 documents remain historical, not corrected into successful execution claims.

## Exact statically established root cause

Pre-repair `scripts/fp005_h04_bootstrap_preflight.py:416` assigned
`resolved_root = fp005_bootstrap.bootstrap(root)`.
`bootstrap` (`scripts/fp005_bootstrap.py:230`, return at :247) returns a report
dictionary, not a filesystem Path. The next statement (:417)
`fp005_bootstrap.authorized_paths(resolved_root)` passes that dictionary through
`authorized_paths` (:154–156) / `validate_layout` (:142–144) into
`_validate_root` (:89–90): **`candidate = Path(root)`** raises TypeError.
This is a return-value / argument contract violation, not a missing package,
dependency installation problem, SQL failure, or positional/keyword-only mismatch.
The R01 booleans were set only after this call, so their false values did not
prove that earlier bootstrap operations themselves failed.

Repair: explicit `resolve_repository_root() -> Path` and
`discover_source_roots() -> tuple[Path, ...]`; `bootstrap()` keeps its report
return contract and callers never treat it as a Path. All direct bootstrap call
sites were searched and reviewed; only this caller consumed the report as a Path.
Other callers discard the report or deliberately inspect it in source tests.

## Additional demonstrable contract defects and repairs

- R01 generic handler discarded the message/frame/step/cause. New inert
  `scripts/fp005_bootstrap_diagnostics.py` captures step, class, bounded sanitized
  message, repository-relative source file/function/line, cause/context chain,
  module, candidate hash and exit code. No locals, source excerpts, environment,
  private config or external absolute traceback paths are emitted.
- Unexpected exception text is untrusted: only closed contract codes and the
  specific Python Path/TypeError wording are retained verbatim; other text is
  withheld with SHA-256, not echoed. Cause/context includes suppressed context
  for diagnosis without exposing raw messages; chains are cycle-safe/bounded.
- Serialization/write failure previously masked the original
  exception or left a success-looking report. `publish_evidence` preserves the
  original diagnostic/native failure code, adds a separate reporting diagnostic,
  fails a previously successful run, and provides independent-encoder and final
  primitive JSON fallbacks. A fallback may exist only on stdout when disk output
  fails; preserve that output. No automatic retry of any operational phase.
- Evidence output is rejected inside the repository or through link/junction
  destinations; archive writes remain external Owner evidence only.
- Shadow protection previously skipped *all* authorized roots, allowing a
  controlled package name in the wrong authorized root to win precedence.
  Detection now checks each controlled name against its exact owning root.
  Loaded package origins are constrained to their package directory, not merely
  the broader `src` directory. Existing shadow denial is not weakened.
- `child_environment(extra=...)` previously allowed protected variables to be
  reintroduced after sanitization. Merge now precedes sanitization.
- Windows drive-relative import paths (`E:relative`) are explicitly rejected.
- Dynamic loader previously accepted any repository file and did not register
  its ModuleSpec-created module during execution, violating dataclass/importlib
  expectations. It now accepts only the existing reviewed capability
  module/path pair and temporarily registers/restores `sys.modules` even on
  failure; no general-purpose execution facility is added.
- PowerShell native-command preference cannot convert an exit into a premature
  exception; interpreter probe uses explicit `sys.exit`, not optimizable asserts.
  Existing interpreter pinning/tokens/candidate integrity remain intact.
- R01 external-missing test used `-S`; CPython 3.12 can change venv prefix without
  site initialization, failing interpreter validation before dependency checking.
  It now injects absent dependency specs in the child while retaining the real
  pinned interpreter and all original classification assertions.
- R01 text-search inertness test rejected the harmless word `subprocess` in
  evidence/helper names. It now checks AST imports for the prohibited execution
  library while retaining the existing forbidden operational-call assertions.

## Authoritative step evidence

`steps` contains PASS / FAIL / NOT_EXECUTED for interpreter validation,
repository-root resolution, source-root discovery, layout, shadow detection,
internal package resolution, external dependencies, internal origins, entry
readiness, dynamic capability loading, and serialization. Dependency presence
is checked before internal imports that need it; this ordering distinguishes
external absence from internal import failure.

`run_step` sets FAIL only for the action actually attempted, records
`failedStep`, and stops dependent work; subsequent steps remain NOT_EXECUTED.
`evidence_serialization` is an independent reporting step attempted even after
failure. A reporting failure does not replace an earlier `failedStep`.
Compatibility booleans remain; false is not authoritative proof of execution.
`currentStep` may name serialization after a failure; `failedStep` and diagnostic
are the authoritative original failure. Candidate preparation failure is
separately marked `candidate_evidence_initialization`.

## Import-time and static review

Bootstrap/diagnostics imports are inert; preflight calls are explicit.
Reviewed chain: pinned PowerShell -> stdlib candidate verifier -> preflight ->
central layout/shadow/path helpers -> external spec/version probes -> six
internal packages -> lab/support/owner/retained/adapter/profile/fixture modules ->
reviewed dynamic capability test module. The imported lab module reads only its
reviewed public profile on import and defines DB/Docker functions; it does not
call them. Capability module defines pytest fixtures/tests and SQL expressions;
loading it does not execute fixtures/tests, engines or migrations.

No product changes, migration execution, resources, credentials, Docker/SQL
connections, capacity workloads, Foundation or test execution are introduced by
preflight. Dynamic/module imports are candidate-bound trusted source, not a
sandbox for malicious replacement code or hostile Python startup hooks.
No new dependency, manual PYTHONPATH, architectural decision or migration.

Static review covered helper signatures/call arguments, Path/report distinction,
source precedence, Windows drive semantics, root/fixture layouts, import cycles,
module registration, env sanitization, exception chains, serialization fallbacks,
step statuses, native exits and candidate/protected bindings. It is not executed
validation. No Python, tests, Ruff, validators, builds, dependency installation,
Docker, PostgreSQL, SQL or migrations were executed by the agent.

## Tests authored, not executed

R01 positive/negative tests retained; two defective test mechanisms repaired
without relaxing outcomes. New
`tests/fp005/test_fp005_h04_r02_diagnostics.py` covers signature binding of direct
callers, Path/report distinction, root discovery/Windows paths, exact TypeError
step/location, PASS/FAIL/NOT_EXECUTED, sanitized cause/context, reporting failures,
original-error/native-exit preservation, wrong interpreter, dynamic path denial,
environment override protection and ordered PowerShell failure-before-success.
R01 coverage still includes missing packages/layout, dependency absence, package
origins, dynamic capability loading, shadowing and import inertness. These are
authored checks, not PASS evidence. Included in Owner focused source suite.

## One consolidated Owner command

```powershell
& 'E:\Enterprise AI Gateway\scripts\fp005_h04_preflights.ps1'
```

The script calls CandidatePreflight first, RetainedMigrationPreflight only after
exit 0, and emits overall PASS only after both return 0. First nonzero native
exit is propagated immediately. It never calls RetainedAdvance; no migration is
authorized by R02. Retained preflight is Owner-only and may inspect Docker/DB
under its existing controls; the bootstrap preflight itself remains
non-operational. Return sanitized bootstrap JSON/stdout (including any reporting
fallback) on failure. Full H04 SECURITY -> A -> C and remaining independent lab
validation/acceptance stay blocked/pending Owner.
