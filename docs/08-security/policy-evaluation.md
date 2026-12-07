# Policy Evaluation

Status: draft engineering specification; no production implementation exists.

## Decision semantics

Resolve trusted subject/action/resource/environment attributes; reject unknown scope. Evaluate platform and organization constraints before workspace/user preferences; combine by intersection and explicit-deny precedence. Return permit/deny, decision ID, policy version, expiry and obligations for row predicates, columns, masks, quotas, locality and exposure. An adapter that cannot enforce an obligation must deny.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Revoke a grant between submission and execution/delivery; assert no protected output. Policy outage/unknown attributes must not reuse expired permits.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

PAP/PIP/PDP/PEP, trusted attributes, five outcomes, restrictive composition and typed obligations are specified without choosing OPA. VAL-006 remains open. See [authoritative details](../06-contracts/policy-dsl.md).
