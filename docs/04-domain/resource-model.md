# Resource Model

Status: draft engineering specification; no production implementation exists.

## Four distinct concepts

Definition: editable authoring identity and ownership. Revision: immutable validated snapshot of an applicable definition. Publication: authorized binding that makes a chosen revision available to a consumer scope. Execution: an invocation with caller, inputs, resolved revisions and policy context.

## Application

Semantic models, metrics, pipelines, tools and assistants need pinned executable revisions. Connections, memberships and runtime attempts have their own state behavior; do not force them into identical lifecycle/database tables. Published snapshots must not be modified by editing a draft. Rollback chooses/copies an authorized earlier snapshot through a new audited operation, not history rewriting.

Architectural separation is Accepted in [ADR-036](../adr/ADR-036-definition-revision-publication-execution-separation.md); per-resource snapshot/publication/storage mechanics remain proposed under VAL-015. Not every resource requires all four concepts.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
