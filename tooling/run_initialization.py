"""One-shot entrypoint for the engineering foundation; no Git operations."""
from __future__ import annotations

import json

from initialize_foundation import (
    ROOT, CREATED, DOCS, ADR_DATA, SUBSYSTEMS, write, title,
    root_files, scaffolding, adrs, subsystems,
)
from build_foundation import CONTENT, domain_docs, security_docs, requirements
from foundation_contracts import contracts, api_docs
from foundation_delivery import frontend, infrastructure, testing, mvp, development, diagrams


def indexes() -> None:
    index = ["# Documentation index", "", "Status: engineering foundation only. Documents are implementation specifications, not implemented product behavior. Accepted ADRs record explicit direction; proposed refinements and unverified library choices remain distinct.", "", "Start with [product boundaries](01-product/product-boundaries.md), [architecture](03-architecture/architecture-overview.md), [MVP scope](12-mvp/mvp-scope.md) and [technical validation register](13-development/open-issues-and-validation.md)."]
    for folder, slugs in DOCS.items():
        index += [f"\n## {title(folder)}", ""]
        index += [f"- [{title(slug)}]({folder}/{slug}.md)" for slug in slugs.split()]
    index += ["", "## Decisions, validation and reporting", "", "- [ADR index — 59 decisions](adr/index.md)", "- [Open issues and technical validation](13-development/open-issues-and-validation.md)", "- [Initialization report](initialization-report.md)", "- [Glossary](glossary.md)", "- [Validation evidence](validation-results.json)"]
    write("docs/documentation-index.md", "\n".join(index))
    write("docs/README.md", """# Engineering documentation

Use the [complete index](documentation-index.md). Read product boundaries → architecture → owning domain/subsystem → contracts/security → relevant ADRs → phase backlog and acceptance tests. All documentation is technical English; no production implementation exists.

## Authority and review

Accepted architecture directions come from the initialization brief, not historical meetings. Lifecycle/publication/versioning/package mechanics have proposed ADRs. Schema fixtures demonstrate shape only; policy, semantics, protocol, capacity, licensing and deployment need separate evidence. PostgreSQL is operational authority; portable configuration is an import/export representation, not a second implicit live store.

## Validation

Run `python scripts/validate_foundation.py --require-jsonschema` with the validation-only dependency installed. See [validation evidence](validation-results.json) and [initialization report](initialization-report.md). No compatibility, performance or production security test pass is inferred from documentation checks.
""")
    terms = {
"Platform instance": "An independently deployed and operated installation, initially dedicated to one enterprise customer.",
"Organization": "Logical enterprise authorization/ownership boundary within a platform instance; may own shared resources.",
"Workspace": "Organization-contained membership and private analytical resource scope.",
"Tenant scope": "Verified organization and optional workspace identity applied across storage, execution and disclosure.",
"Control plane": "Management of definitions, identity, policies, ownership, publications and deployment state.",
"Data plane": "Authorized source access, computation, artifacts, output enforcement and runtime resource management.",
"Bounded context": "Model, language and ownership boundary; not automatically a separate microservice.",
"Definition": "Editable resource authoring identity; does not itself pin executable state.",
"Revision": "Immutable definition snapshot for reproducibility where appropriate to the resource.",
"Publication": "Authorized binding of a chosen revision to an allowed consumer scope.",
"Execution": "Invocation with caller, inputs, pinned revisions, policy and observed outcome.",
"Semantic model": "Product-owned physical, logical and business definitions independent of execution engine.",
"Metric": "Typed business calculation with semantic scope, grain, dimensions and aggregation semantics.",
"Logical Analytical Representation": "Product-owned typed operators between semantic DSL and engine-specific plan.",
"Analytical pipeline": "Typed declarative analytical DAG, not a general-purpose operational workflow.",
"Analytical tool": "Governed callable definition referencing an authorized analytical revision with typed I/O.",
"MCP endpoint": "Logical protocol route with scoped tool catalogue and consumer policies; not a physical server per route.",
"Policy obligation": "Mandatory constraint such as row predicate, mask, quota or locality that an enforcement point must honor or deny.",
"AI exposure": "Separately authorized disclosure of metadata/samples/results to an LLM; not implied by reading.",
"Materialization": "Explicitly permitted persistent analytical copy of source/derived data in managed storage.",
"Result envelope": "Common structured data, schema, execution, quality and authorized provenance contract.",
"Oracle AI": "External enterprise automation/orchestration consumer, not a mandatory product dependency or Oracle Database.",
"ResourcePack": "Portable package kind for versioned definitions/dependencies; not a bundle of raw data or credentials.",
"P0 / P1 / P2": "Mandatory Balanced MVP / MVP enhancements / post-MVP target boundaries.",
}
    write("docs/glossary.md", "# Glossary\n\n" + "\n\n".join(f"## {name}\n\n{meaning}" for name,meaning in terms.items()) + "\n\nSee [contract conventions](06-contracts/contract-conventions.md) for wire naming and version axes.")


def report() -> None:
    write("docs/initialization-report.md", """# Engineering foundation initialization report

Status: foundation generated; human architecture review and production implementation pending.

## Artifacts

- Monorepo responsibilities cover seven application directories, seventeen package directories, extension categories, schemas/examples, infrastructure/deployment targets and test layers. Background worker separation is documented under the control-plane host; no unnecessary microservice was introduced.
- Root README, contributor/security/change guidance, agent instructions, editor/ignore/environment examples and initialization plan exist. Scoped agent instructions cover apps/packages/extensions.
- Every requested documentation path is populated; see the [complete index](documentation-index.md). Product, requirements, DDD/hexagonal boundaries, security, frontend, infrastructure, tests, MVP and roadmap are covered.
- All 59 ADRs exist. ADR-036/037/038/041/045 are Proposed refinements; remaining requested directions are Accepted, without claiming verified technology choices.
- Fifteen draft JSON Schemas plus synthetic JSON examples cover the requested initial contracts. Additional listed resource kinds require specific schemas before enablement.
- Mermaid source covers the required thirteen architecture/sequence views plus conceptual ER and implementation dependency views.

Exact generated paths are in the [artifact manifest](foundation-manifest.json). Validation counts and actual check results are in [validation evidence](validation-results.json); do not infer product test passes from structural checks.

## Preservation and Git

Existing images under `resources/images/` are not modified, deleted, staged or published. Their publication is excluded by a new ignore rule pending user review. Git remote/branch configuration is untouched by initialization. No commit or push is performed.

## Validation scope

The validator checks required artifact coverage, documentation links/fragments, ADR numbering/status/sections, subsystem section coverage, unique requirement definitions/reference families, JSON parsing, schema drafts/local references, positive fixtures and structural negative cases when jsonschema is available. It records actual execution results separately. Prose security consistency and Mermaid rendering need human review; no product code, deployment, license, MCP/BI/SQL compatibility or benchmark tests were run.

## Open decisions and technology gates

All unresolved questions are tracked in the [central register](13-development/open-issues-and-validation.md), including licensing, dependency versions, MCP, SQL dialects, cross-source limitations, policy enforcement, sandbox, BI protocols, secure plane channels, capacity/SLOs, air-gap distribution, secrets and recovery. No legal conclusion or supported-version matrix is fabricated.

## Recommended next task

Review Phase 0 artifacts and proposed ADR refinements. Then authorize a narrowly scoped Phase 1 vertical slice: organization/workspace identity and membership domain contracts plus two-tenant denial tests, policy/secret/audit ports and bootstrap design. Resolve VAL-006/013/016/017 before protected runtime effects. Do not start production implementation before that review.
""")


def main() -> None:
    root_files()
    scaffolding()
    adrs()
    subsystems()
    domain_docs()
    security_docs()
    requirements()
    contracts()
    api_docs()
    frontend()
    infrastructure()
    testing()
    mvp()
    development()
    diagrams()
    expected = {f"{folder}/{slug}" for folder, slugs in DOCS.items() if folder != "05-subsystems" for slug in slugs.split()}
    missing = expected - CONTENT.keys()
    if missing:
        raise RuntimeError(f"Missing substantive documentation: {sorted(missing)}")
    for path, body in sorted(CONTENT.items()):
        write("docs/" + path + ".md", f"# {title(path.split('/')[-1])}\n\nStatus: draft engineering specification; no production implementation exists.\n\n{body}\n\n## Documentation navigation\n\nSee the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).")
    indexes()
    report()
    manifest = {
        "status": "foundation-only",
        "documentationPaths": [f"docs/{folder}/{slug}.md" for folder, slugs in DOCS.items() for slug in slugs.split()],
        "adrCount": len(ADR_DATA),
        "subsystemCount": len(SUBSYSTEMS),
        "generatedPaths": sorted(set(CREATED + ["INITIALIZATION-PLAN.md", "scripts/validate_foundation.py", "docs/foundation-manifest.json", "docs/validation-results.json"])),
        "preservedUserDirectory": "resources/images",
        "noProductionImplementation": True,
    }
    write("docs/foundation-manifest.json", json.dumps(manifest, indent=2))
    print(f"Generated {len(set(CREATED))} files; {len(manifest['documentationPaths'])} required documentation pages, {len(ADR_DATA)} ADRs.")


if __name__ == "__main__":
    main()
