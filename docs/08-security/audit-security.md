# Audit Security

Status: draft engineering specification; no production implementation exists.

## Protected evidence

Audit records identify actor, tenant/workspace, action, resource/revision, decision, outcome, timestamp and correlation. Separate append rights from audit-reader and retention administration; protect integrity and detect gaps. Exclude raw secrets, prompts, samples and parameters by default. Mandatory security writes require durable audit intent; detailed fail-closed/spool policy must be approved.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Inject audit outage/tampering, log injection and secret canaries. Assert denied operations remain non-disclosing and protected mutations do not commit without required audit intent.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

Durable mandatory intent, transport versus storage failure, bounded spool overflow, integrity and retention behavior are explicit; VAL-017 remains open. See [authoritative details](../06-contracts/audit-event.md).
