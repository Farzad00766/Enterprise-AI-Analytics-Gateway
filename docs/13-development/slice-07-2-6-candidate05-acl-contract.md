# Candidate05: semantic Function ACL equivalence

Architecture Owner approval is limited to offline correction. No target, role,
grant, provisioning order or applied migration changes are made.

## Exact comparison contract

`slice0726_function_acl.py` parses the PostgreSQL array layer and the aclitem
identifier layer independently. Quoted identifiers, doubled identifier quotes,
and array-layer backslash escaping are handled before recognizing grantee,
EXECUTE privilege, grant option and grantor. PUBLIC's empty grantee is distinct
from a named role. Unsupported privileges, malformed arrays, ambiguous tokens
and unsupported representations fail closed.

For comparison only, parsed entries are sorted. Entries are not deduplicated.
NULL ACL and empty ACL remain distinct. All non-ACL function fields and the row
ordering remain exact. No unrelated projection sections are canonicalized.
The reviewed integrity-lock writer grant is removed as one exact semantic entry;
all other Attribution delta checks remain in force.

`slice072_catalog.verify_delta()` compares both expected and observed function
ACLs under this contract. The original independent function-definition, effective
privilege, column, constraint and RLS checks remain mandatory.
`security_equivalent()` validates each raw security projection hash separately
and compares definition hashes exactly. Recovery assessment and the isolated
target execution/continuation checks use this same contract. Canonical capture
equality and row commitments remain exact; no historical capture/hash is rewritten.

## Immutable evidence and source transition

Candidate04 manifest, inventory, offline reports, owner review `v726-review02`,
failed diagnostic `owner01`, investigation and standalone proof remain frozen.
The Candidate04 review ZIP is retained with its original SHA-256:
`04185ff5ce90136da7bd7a5217790be2978381b8af72483f4fe268faec152a20`.

The original standalone diagnostic/proof attestation tests are run unchanged
against the extracted, hash-pinned Candidate04 archive. Their provenance is
explicitly recorded by the offline runner; they do not attest current sources.
All current correction tests and remaining regressions run against Candidate05.
No historical test ID is removed or skipped.

Candidate05 requires fresh independent source review, fresh offline evidence
and a fresh Stage 09 offline review tag. That review explicitly binds the
Candidate04 archive, accepted owner review and frozen discrepancy evidence.
Candidate04 reports are never relabeled or rebound as Candidate05.
New inventory/manifest files use candidate-suffixed names.

## Existing-target verification after separate owner authorization

First review the Candidate05 source package and fresh offline reports. Then:

```powershell
.\.venv-validation\Scripts\python.exe -B scripts/run_slice0726_recovery.py `
  --stage review --tag v726-review05 --authorize-review `
  --reviewed-source-sha "<Candidate05-correctiveSourceSha256>" `
  --offline-tag candidate05-final --quality-tag candidate05-final --foundation-tag candidate05-final
```

Only after independent review and explicit live read-only owner authorization,
verify the existing isolated target with a fresh evidence destination:

```powershell
.\.venv-validation\Scripts\python.exe -B scripts/run_slice0726_target.py `
  --stage verify --config "<existing-isolated-config-path>" `
  --output "docs/slice-07-2-6-policy-verify-owner05.json" `
  --reviewed-source-sha "<Candidate05-correctiveSourceSha256>" --authorize-owner
```

Neither command was executed in this delivery. Do not initialize, migrate,
provision, rebuild, or repeat the old Candidate04 diagnostic. A verification pass
would still require independent review; it does not authorize Stage 09 recovery
or Stage 10. Gate A remains Blocked and Production Runtime remains Disabled.
