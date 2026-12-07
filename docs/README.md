# Engineering documentation

Use the [complete index](documentation-index.md). Read product boundaries → architecture → owning domain/subsystem → contracts/security → relevant ADRs → phase backlog and acceptance tests. All documentation is technical English; no production implementation exists.

## Authority and review

Accepted architecture directions come from the initialization brief, not historical meetings. Lifecycle/publication/versioning/package mechanics have proposed ADRs. Schema fixtures demonstrate shape only; policy, semantics, protocol, capacity, licensing and deployment need separate evidence. PostgreSQL is operational authority; portable configuration is an import/export representation, not a second implicit live store.

## Validation

Run `python scripts/validate_foundation.py --require-jsonschema` with the validation-only dependency installed. See [validation evidence](validation-results.json) and [initialization report](initialization-report.md). No compatibility, performance or production security test pass is inferred from documentation checks.

Phase 0.1 extends that historical workflow: use the [portable isolated environment](../CONTRIBUTING.md) with `--require-jsonschema --require-openapi`. Read the [hardening report](13-development/architecture-hardening-report.md) and [current results](hardening-validation-results.json). The original initialization report/results above remain historical and are not rewritten to represent new checks.
