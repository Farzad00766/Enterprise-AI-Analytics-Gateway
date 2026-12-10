# Slice 06.3 validation harness remediation

**AUD-VALIDATION-003** affects publication of developer validation evidence for P1-011 and
VAL-017. Audit Management owns the durable intent and outbox interfaces under
FR-AUDITINTENT-001 and AC-AUDITINTENT-001. This remediation is confined to the validation
workflow. Its evidence records sit outside the Audit domain, application and database contracts.
[Audit contract](../06-contracts/audit-event.md) · [Audit foundation](slice-06-audit-foundation.md)

## Root cause and reproduction

In the original `scripts/audit_lease_validation.py`, `main()` opened the **final**
`docs/slice-06-3-user-all01.json` with mode `x` at line 248. It held that file open
while the runner finished and while the Foundation subprocess ran at lines 301–313.
`validate_foundation.main()` calls `validate_hardening()` at lines 298–299.
`validate_hardening()` discovers repository JSON at line 65 and parses it at lines 66–70.
At scan time, the final stage report existed at zero bytes. The exception handler retained
`stage-not-completed` and wrote the complete failure report at original line 391, so parsing
the file after the wrapper stopped succeeded.

Before editing the harness, a synthetic run invoked the original `main()` with a disposable
repository and a stub test subprocess. At its Foundation call, the real hardening JSON scan
returned exactly `Invalid JSON: docs\slice-06-3-user-synthetic.json: Expecting value: line 1 column 1 (char 0)`.
The original stage returned 1 and published parseable failed evidence. The same JSON scan on
the same directory then found no JSON errors. The isolated fixture omits unrelated contracts,
so the experiment stops after the JSON scan. A regression test retains this demonstration and
the corrected lifecycle is tested through `main()` with a simulated child process.
[Hardening discovery](../../scripts/validate_hardening.py#L65) ·
[Publication and recovery tests](../../tests/audit/test_audit_lease_evidence.py)

All Slice 06.3 stages shared the empty final reservation. The separate test runner also wrote
its final JSON directly, and the password benchmark used a direct final write through its
configured output path. The validator writes a valid placeholder before link checks and rewrites
its output after scanning. Slice 06.3 now supplies a scratch output for that subprocess.
The older Slice 06.2 staged writer has a similar direct-write pattern at
`scripts/audit_validation.py:450`, although its Combined wrapper invokes Foundation after the
test runner finishes. Concurrent scanners could still see its incomplete outputs. Those legacy
entry points and the general Foundation writer were outside this remediation.
[Legacy writer](../../scripts/audit_validation.py#L450) ·
[Legacy wrapper](../../scripts/run_audit_validation.ps1#L50) ·
[Foundation writer](../../scripts/validate_foundation.py#L282)

## Publication guarantees

A same-directory `.reserved` directory uses exclusive creation to reserve the final name.
The writer serializes and checks complete UTF-8 JSON objects, rejecting duplicate properties,
nonfinite numbers and invalid JSON. Raw regression, benchmark, Foundation and stage reports
publish from same-volume scratch files with a non-JSON suffix. On local Windows, `os.rename`
fails if the destination exists and publishes the closed file in one namespace operation.
The POSIX branch uses a same-volume hard link to enforce exclusive creation. The Windows
branch was tested here. Supporting filesystems must implement the stated namespace semantics.
[Reservation and publication](../../scripts/audit_lease_evidence.py#L13) ·
[Stage and subprocess integration](../../scripts/audit_lease_validation.py#L116) ·
[Offline/combined runner](../../scripts/run_slice063_tests.py#L42)

Foundation can see either an absent final artifact or a complete JSON file. Its recursive
coverage stays intact. A child process that finishes with a valid failing report leaves that
failure available for review. An abrupt interruption can leave a retained reservation, scratch
data, or some complete companion reports. Absent or incomplete prerequisites confer no
eligibility. Reserve another tag after investigating an abandoned attempt. Publication is per
file. There is no multi-file transaction, power-loss durability claim, or security boundary
against an operator who can alter local code and files. Windows sandbox execution denied
hard-link creation, which led to the tested Windows rename implementation.

## Evidence inventory and preservation

All 17 original Slice 06.3 user artifacts and 58 historical Slice 06.2 JSON artifacts matched
their pre-edit byte counts and SHA-256 hashes. The inventory includes sizes, hashes, source map
comparisons, all 19 migration fingerprints and the application/test population results.
The 24,122-byte `all01` artifact matched
`aaba7e938b4407b44978f36516e56bd4751f6a83f057c052e181f7710ff59d99`.
Its stage remains failed. The original test report records 669/669, exit 0, and zero failures,
errors or skips. Its Foundation report still records one invalid-JSON error. The original
Combined, test and reviewed PostgreSQL artifacts all carry the same 188-entry source map.
[Preservation inventory](../slice-06-3-harness-remediation-preservation.json) ·
[Original stage](../slice-06-3-user-all01.json) ·
[Original tests](../slice-06-3-user-all01-tests.json) ·
[Original Foundation](../slice-06-3-user-all01-foundation.json)

Both Python/SQL pairs for the applied `s06_001` and `s063_001` revisions match their historical
fingerprints. The other 15 migration artifacts also match. Product source and PostgreSQL test
fingerprints match the original execution, and the related public product paths and metadata
match the historical inventory. The captured user evidence shows 26 preserved table snapshots,
`audit.transition(text, text, text, text, text, integer)` as the sole changed function
definition, and boundary SHA-256
`369e82f485ce4382675b8e183572fc8d475922162c0ad90abd6ffffa9eb86b21`.
The captured `[3142, true]` sequence applies only before regression. Current database state
requires the later user-operated capture.

## Source changes and recovery eligibility

- Changed validation entry points `scripts/audit_lease_validation.py`,
  `scripts/run_audit_lease_validation.ps1` and `scripts/run_slice063_tests.py`.
- Added `scripts/audit_lease_evidence.py` and `scripts/audit_lease_recovery.py`.
- Adapted the existing offline Preflight test in `tests/audit/test_audit_lease_hardening.py`
  to use an isolated real directory. Its identifier and read-only assertions are preserved.
  The original and exact accepted new hashes are recorded separately.
- Added 21 offline tests in `tests/audit/test_audit_lease_evidence.py`. The other 184 historic
  source-map entries match exactly.

Recovery is restricted to the pinned original `all01` failure and reviewed `pg01`. It
checks the exact report hashes, stage outcomes, original test process command and exit status,
669 combined and 180 PostgreSQL identifiers, all 624 prior identifiers, zero failures/errors/skips,
the known Foundation failure, and exact source scope. Local Git is used for read-only file
inventory. It checks historical public product metadata separately from the execution source map.
Any further source change requires a new review. Recovery then generates fresh offline test,
discovery and clean Foundation artifacts. It records their hashes and marks
`postgresqlTestsExecuted=false`. The original execution remains bound to its original sources.
Capture-After recomputes these checks against the current sources and saved evidence hashes.
Recovery evidence satisfies only that predecessor edge.
[Recovery validation](../../scripts/audit_lease_recovery.py#L161) ·
[Predecessor validation](../../scripts/audit_lease_validation.py#L88)

## Offline validation

Using `.venv-validation\Scripts\python.exe`, the verified suite
`-B scripts/run_slice063_tests.py --suite offline --output docs/slice-06-3-harness-remediation-verified-offline.json`
returned 0 with **510/510 passed** (489 original, 21 added), zero failures, errors and skips.
`-B scripts/run_slice063_tests.py --suite all --discover-only --output docs/slice-06-3-harness-remediation-verified-discovery.json`
returned 0 with **690 unique IDs** (510 offline, 180 PostgreSQL), zero tests executed, and all
669 original IDs preserved. The first complete run retained one old Preflight mock error
before the fixture adaptation. Ruff check and formatting, Mypy on the four changed/new
Python scripts, PowerShell parse, and import boundaries (86 modules) passed.
[Verified offline report](../slice-06-3-harness-remediation-verified-offline.json) ·
[Discovery report](../slice-06-3-harness-remediation-verified-discovery.json) ·
[Initial offline attempt](../slice-06-3-harness-remediation-offline.json)

Foundation uses the existing validation interpreter with
`scripts/validate_foundation.py --require-jsonschema --require-openapi` and an isolated scratch
output. It returned 0 with `passed=true`, empty errors and warnings, 25 schemas, 89 positive
examples, 585 rejected structural mutations, 41 OpenAPI operations, 353 OpenAPI examples and
1,897 JSON files scanned. The run is recorded in
`docs/slice-06-3-harness-remediation-verified-foundation.json`. Its published bytes and the
verified offline/discovery reports also passed the recovery companion checks offline.

## Remaining user work

Review the eligibility evidence and run the [recovery handoff](slice-06-3-validation-recovery-handoff-v1.md)
under a new exclusive tag. Then perform Capture-After, final Repeat and Verify as separate user
decisions and provide evidence for closeout. This work included offline synthetic tests,
read-only file inventory and Foundation validation. No live PostgreSQL, Docker, fixture,
migration, dependency installation, Git staging, commit or push operations were executed.
Slice 06.3 acceptance is pending. P1-011 remains Partial, VAL-017 Open, Gate A blocked and
Production Runtime disabled. AUD-INTEGRITY-002 remains reserved for Slice 06.4.
