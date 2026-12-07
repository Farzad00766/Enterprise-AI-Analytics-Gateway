# Documentation Maintenance

Status: draft engineering specification; no production implementation exists.

## Sources of authority

Product boundaries and explicit accepted ADRs constrain specs. The MVP scope controls release priority. Subsystem files define stable requirement IDs; requirement registries reference rather than redefine them. Schemas govern draft structural shape; application specs govern semantic/security validation. The open register records unresolved decisions.

When changing contracts update examples, API drafts, related specs, traceability and negative tests in one review. Keep relative links valid and ADR IDs stable. Never regenerate over hand-edited files with the one-shot initializer. Run the maintained foundation validator; inspect Mermaid and prose manually because structural checks cannot prove architectural consistency.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
