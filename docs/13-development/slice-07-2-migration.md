# Slice 07.2 candidate migration — audit attribution, Workspace scope, protected admission

Candidate revision `s072_001`, predecessor `s064_001`. The migration is **not executed**. It
preserves every historical event, outbox obligation, claim history, integrity block, sequence and
ownership row. The only physical change to `audit.events` is the addition of four nullable columns,
which changes the whole-row `to_jsonb` projection without changing any historical value or digest.

## Migration compatibility table

| Object | Existing definition | Candidate definition | Compatibility / security / data impact | Privilege | Verification | Disposition |
|---|---|---|---|---|---|---|
| `audit.events.initiating_principal_id` | absent | `varchar(128)` NULL | Additive nullable column; historical rows NULL; identifier grammar checked | migrator | `\d audit.events` | forward-only |
| `audit.events.initiating_principal_type` | absent | `varchar(32)` NULL | Additive; closed principal-type set | migrator | catalog | forward-only |
| `audit.events.executing_principal_id` | absent | `varchar(128)` NULL | Additive | migrator | catalog | forward-only |
| `audit.events.executing_principal_type` | absent | `varchar(32)` NULL | Additive | migrator | catalog | forward-only |
| `audit_actor_identifier_check` | absent | CHECK on the four columns | Enforces grammar/type; v1alpha1 rows trivially satisfy | migrator | `pg_constraint` | forward-only |
| `audit_actor_model_check` | absent | CHECK discriminating v1alpha1 vs v1alpha2 | v1alpha1 never carries actor columns; v1alpha2 requires distinct actors and NULL legacy principal | migrator | `pg_constraint` | forward-only |
| `audit.workspace_owned(text,text)` | absent | SECURITY DEFINER, migrator-owned, reads `organization.workspaces` | Narrow ownership fact only; no runtime table access | migrator owner; EXECUTE to writer | `has_function_privilege` | forward-only |
| `audit.integrity_status(text)` | absent | SECURITY DEFINER, org-locked, returns block reason or NULL | Read-only status for admission; never clears blocks | dispatch/audit EXECUTE | live body | forward-only |
| `audit.append_event_v2(...)` | absent | versioned append, workspace-verified, dual-actor | No new direct runtime table access; replaces nothing | writer owner; audit EXECUTE | live body | forward-only |
| `audit.protected_append_v2(...)` | absent | integrity-checked append under org lock | Denies new protected operations when blocked | writer owner; audit EXECUTE | live body | forward-only |

No existing function, RLS policy, sequence, grant, or table is dropped or replaced. `recover`,
`transition`, `dispatch_ready`, `integrity_*` and the `v1alpha1` append are untouched.

## Rollback / forward recovery

Downgrade is explicitly disabled; restoring the vulnerable single-actor-only state is never
permitted. Recovery from a failed/ambiguous commit requires a separately reviewed read-only
investigation followed by a forward-only migration; silent retry, broad grants, credential rotation
and data reset are not authorized.

## Migration guard

`s072_001_audit_attribution.py` rejects `upgrade()` before `op.get_bind()` unless the reviewed
`audit_attribution_validation == "slice072-v1"` Config attribute is present, and then checks the
exact predecessor `s064_001`. No default path, no application-startup migration, no fixture
authorization implies migration authorization.
