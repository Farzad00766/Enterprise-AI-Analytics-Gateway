"""Create documentation and draft contracts, never production logic or Git changes.

One-shot repository initialization utility. Existing differing files cause failure.
"""
from __future__ import annotations

import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CREATED: list[str] = []


def write(path: str, text: str) -> None:
    target = ROOT / path
    content = text.strip() + "\n"
    if target.exists() and target.read_text(encoding="utf-8") != content:
        raise RuntimeError(f"Refusing to overwrite existing file: {path}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8", newline="\n")
    CREATED.append(path)


def title(slug: str) -> str:
    words = {"ai": "AI", "bi": "BI", "mcp": "MCP", "api": "API", "dsl": "DSL", "sql": "SQL", "erd": "ERD", "llm": "LLM", "sdk": "SDK"}
    return " ".join(words.get(w, w.capitalize()) for w in slug.split("-"))


DOCS = {
"01-product": "product-vision product-definition product-scope product-boundaries product-principles actors-and-personas use-cases oracle-ai-integration",
"02-requirements": "functional-requirements non-functional-requirements security-requirements deployment-requirements data-governance-requirements requirements-traceability",
"03-architecture": "architecture-overview system-context container-architecture component-architecture logical-architecture software-architecture deployment-architecture control-plane data-plane hybrid-data-architecture hybrid-ai-architecture execution-architecture integration-architecture scalability-architecture",
"04-domain": "bounded-contexts context-map domain-model conceptual-erd aggregate-design resource-model resource-ownership resource-sharing resource-lifecycle resource-versioning tenant-isolation domain-events",
"05-subsystems": "identity-management organization-management workspace-management connector-framework intelligent-discovery data-catalog semantic-engine metrics-engine query-engine query-workbench analytics-engine pipeline-engine analytics-pipeline-studio execution-runtime result-management analytical-trust-framework mcp-gateway dynamic-tool-registry ai-tool-management bi-access-gateway bi-connector-framework analytics-assistant llm-provider-framework analytics-workspace monitoring-engine scheduling analytical-events policy-engine visual-policy-designer extension-framework private-marketplace industry-packs configuration-engine deployment-management audit-and-observability",
"06-contracts": "contract-conventions resource-schema resource-package-schema semantic-dsl metric-dsl query-dsl pipeline-dsl analytical-tool-dsl policy-dsl execution-plan execution-job execution-result result-envelope connector-contract analytical-node-contract extension-manifest llm-provider-contract event-envelope error-contract pagination-contract versioning-contract",
"07-api": "api-conventions authentication-api organization-api workspace-api connector-api catalog-api semantic-api metrics-api query-api pipeline-api execution-api result-api tool-api mcp-api assistant-api bi-api monitoring-api policy-api extension-api configuration-api",
"08-security": "security-architecture threat-model authentication authorization policy-evaluation tenant-security data-classification row-column-security data-masking secret-management query-security mcp-security ai-security bi-export-security connector-security plugin-isolation execution-isolation network-security audit-security security-testing",
"09-frontend": "frontend-architecture navigation-architecture design-system application-state connector-studio semantic-modeling-studio query-workbench pipeline-studio tool-management-studio assistant-studio analytics-workspace monitoring-studio governance-center deployment-center",
"10-infrastructure": "technology-stack technology-evaluation database-strategy message-broker cache-strategy object-storage job-execution deployment-strategy on-premise-deployment air-gapped-deployment backup-and-recovery observability capacity-planning",
"11-testing": "testing-strategy unit-testing integration-testing contract-testing security-testing performance-testing end-to-end-testing acceptance-testing",
"12-mvp": "mvp-scope mvp-architecture feature-priorities mvp-use-cases mvp-acceptance-criteria mvp-exclusions mvp-release-checklist",
"13-development": "repository-structure development-standards python-standards typescript-standards dependency-rules coding-agent-guidelines development-roadmap implementation-backlog implementation-dependencies definition-of-ready definition-of-done documentation-maintenance",
"14-diagrams": "system-context container-diagram component-diagram control-data-plane domain-context-map resource-relationships analytical-query-sequence pipeline-execution-sequence mcp-tool-execution-sequence assistant-execution-sequence policy-enforcement-sequence data-lineage deployment-topology",
}

ADR_DATA = [
("Standalone Product", "Own backend, frontend, state, identity, configuration, deployment and release lifecycle; no required Oracle AI runtime.", "A module hosted inside Oracle AI", "Independent operation and customer deployment are mandatory", "03-architecture/architecture-overview"),
("Oracle AI Interoperability", "Treat Oracle AI as an external consumer through MCP, REST, analytical events, webhooks, SDKs or a dedicated adapter.", "Oracle-specific domain entities", "Standards preserve independence", "01-product/oracle-ai-integration"),
("Hybrid AI Architecture", "Make assistants optional clients of governed services; all calculations run in the analytics core.", "LLM-driven execution core", "Analytics must remain available offline without an LLM", "03-architecture/hybrid-ai-architecture"),
("LLM-Independent Core", "Use provider ports; domain and engine packages cannot import LLM SDKs.", "Provider SDK types in domain models", "Provider churn must not alter analytical semantics", "05-subsystems/llm-provider-framework"),
("Hybrid Data Architecture", "Offer virtual access and explicitly permitted managed analytical storage; never require replication.", "Mandatory enterprise data ingestion", "Sovereignty and freshness differ by source", "03-architecture/hybrid-data-architecture"),
("Visual Semantic Modeling", "Provide a visual editor over the product-owned physical, logical and business DSL.", "Database-specific semantic definitions", "Human modelers need inspectable engine-independent definitions", "09-frontend/semantic-modeling-studio"),
("Organization and Workspace Architecture", "Scope resources to organization or workspace and resolve explicit memberships on every request.", "A single global resource namespace", "Enterprise sharing must coexist with workspace isolation", "04-domain/tenant-isolation"),
("Federated Semantic Architecture", "Allow authorized workspaces to reference pinned organization-level models and controlled extensions.", "Copy every shared model into each workspace", "Sharing must preserve ownership and revision provenance", "05-subsystems/semantic-engine"),
("Extensible Analytics Engine", "Execute approved typed analytical algorithms through engine and extension ports.", "Hardcoded algorithm catalogue", "Advanced algorithms evolve independently", "05-subsystems/analytics-engine"),
("Dynamic Analytical MCP Tools", "Generate authorized tools from governed resource publications rather than source-code handlers per business tool.", "Static hardcoded business tools", "Business resource changes should not require application redeployment", "05-subsystems/dynamic-tool-registry"),
("No-Code Analytical MCP Builder", "Publish tools through validated declarative definitions and authorization checks.", "Administrator-written Python for each tool", "Authorized analysts must publish without source changes", "05-subsystems/ai-tool-management"),
("Multiple Logical MCP Endpoints", "Route logical endpoint paths to isolated tool catalogues within a gateway deployment.", "One physical MCP server per workspace", "Logical isolation need not multiply processes", "05-subsystems/mcp-gateway"),
("Visual Analytics Pipeline", "Represent analytical pipelines as typed declarative DAGs with only approved analytical nodes.", "General-purpose workflow engine", "Analytical composition must not become operational automation", "05-subsystems/pipeline-engine"),
("Analytics-Only Product Boundary", "Deny arbitrary shell, HTTP, operational writes, RPA and general-purpose business workflows.", "General enterprise automation platform", "A constrained product boundary enables enforceable analytical safety", "01-product/product-boundaries"),
("Proactive Intelligence", "Support scheduled and continuous analytical evaluation producing governed events; external consumers own operational responses.", "Execute business actions after alerts", "Analytical detection is distinct from automation", "05-subsystems/monitoring-engine"),
("AI-Native Analytics Workspace", "Combine optional conversation with tables, charts, exploration and saved analyses.", "Chat-only product or full BI replacement", "Users require inspectable analytical evidence even without AI", "05-subsystems/analytics-workspace"),
("BI Connector Framework", "Separate dataset exposure, metric export and native semantic integration behind BI adapter contracts.", "Claim universal BI compatibility through CSV", "Different consumers require independently verified integration behavior", "05-subsystems/bi-connector-framework"),
("Intelligent Connector Framework", "Separate inbound read-only source contracts from outbound analytical export contracts.", "Unrestricted bidirectional connectors", "Source credentials must not enable operational mutation", "05-subsystems/connector-framework"),
("Permission-Driven Data Discovery", "Authorize metadata, sampling, profiling, sensitive detection and AI exposure separately.", "Automatic full discovery on connection creation", "Connection ownership does not grant data or LLM disclosure rights", "05-subsystems/intelligent-discovery"),
("Central Policy Engine", "Combine RBAC, ABAC, resource and data policies through a single fail-closed policy port.", "Independent UI-only role checks", "All protocols and runtimes need consistent enforcement", "05-subsystems/policy-engine"),
("Visual Policy Designer", "Edit typed policy definitions with simulation and validation; server evaluation remains authoritative.", "Client-side policy enforcement", "Visual authoring cannot become an authorization bypass", "05-subsystems/visual-policy-designer"),
("Control Plane and Data Plane", "Keep management state in the control plane and enforce execution/output policies in the data plane.", "All queries inside API request workers", "Execution isolation and sovereignty require distinct responsibilities", "03-architecture/control-plane"),
("On-Premise First", "Ship independently operable single-data-plane on-premise deployment; preserve air-gap and future cloud paths.", "Cloud-only managed service", "Enterprise data locality and offline operation are required", "03-architecture/deployment-architecture"),
("Unified Extension Framework", "Register versioned capability manifests with integrity checks and enforce capabilities in isolated runtimes.", "In-process unrestricted plugins", "Third-party behavior must not inherit application authority", "05-subsystems/extension-framework"),
("Private Extension Marketplace", "Plan an enterprise-approved private registry with installation, update and rollback policies.", "Public marketplace in P0", "Supply-chain controls precede broad distribution", "05-subsystems/private-marketplace"),
("Hybrid Modular Architecture", "Use a modular monolith for management and separate query, analytics, extension, background job and scheduler processes.", "A microservice for every bounded context", "Initial transactional simplicity must coexist with risky execution isolation", "03-architecture/software-architecture"),
("Python Backend and TypeScript Frontend", "Use Python backend and TypeScript React frontend as baseline; validate individual library versions separately.", "One language for every runtime", "Analytical ecosystem and typed UI needs favor distinct stacks", "10-infrastructure/technology-stack"),
("Monorepo Architecture", "Version applications, packages, contracts, docs and deployment definitions in one repository with explicit boundaries.", "Independent repository per component", "Contract evolution requires coordinated review", "13-development/repository-structure"),
("Domain-Driven Design", "Model bounded contexts with named owners, aggregates, invariants and explicit inter-context contracts.", "One shared unrestricted database model", "Analytical semantics and generic administration change for different reasons", "04-domain/bounded-contexts"),
("Hexagonal Architecture", "Keep domain pure; application services depend on ports and infrastructure implements adapters.", "Framework ORM objects as domain entities", "Testing and replacement require dependency inversion", "13-development/dependency-rules"),
("Engine-Independent Analytics Core", "Compile product DSL to logical representation, execution plan and engine interface.", "DuckDB or Ibis expressions as public domain model", "Routing and future engines must not redefine business semantics", "05-subsystems/query-engine"),
("Contract-First Development", "Review versioned schemas, errors and interfaces before implementation; test adapters against contracts.", "Generate public contracts from accidental ORM shapes", "Consumers need predictable versioned interfaces", "06-contracts/contract-conventions"),
("Open Standards First", "Prefer REST, OIDC, OAuth and verified MCP while distinguishing proposed from tested protocol compatibility.", "Proprietary required integration protocols", "Portability must be supported by evidence", "03-architecture/integration-architecture"),
("Domain Architecture", "Use the declared core, supporting and generic context inventory; prohibit cross-context table ownership.", "A generic CRUD context for every resource", "Ownership and transaction invariants differ by domain", "04-domain/domain-model"),
("Resource Ownership Model", "Assign each resource an owning organization, optional workspace, accountable owner and context owner.", "Implicit ownership from the last editor", "Ownership must survive membership and publication changes", "04-domain/resource-ownership"),
("Definition Revision Publication Execution Separation", "Model editable definition, immutable revision, publication binding and execution identity separately.", "Execute mutable draft state by resource ID alone", "Reproducibility requires pinned executable inputs", "04-domain/resource-model"),
("Flexible Resource Lifecycle", "Use Draft, Published and Archived where applicable; resource-specific states remain possible and no uniform lifecycle is mandatory.", "Mandatory standardized lifecycle for every resource", "Simple resources should not inherit enterprise workflow complexity", "04-domain/resource-lifecycle"),
("Configurable Publishing Policies", "Offer Direct, Validated and Governed publishing; all modes require structural, security and authorization checks, not universal human approval.", "Human approval for every publication", "Governance must be configured rather than imposed", "04-domain/resource-lifecycle"),
("Flexible Tenant Isolation", "Begin with dedicated deployment and PostgreSQL instance per customer plus organization/workspace isolation; design future dedicated storage ports.", "Only shared SaaS database tenancy", "Isolation must match enterprise deployment needs", "04-domain/tenant-isolation"),
("Controlled Resource Sharing", "Grant explicit revision-aware resource access without changing ownership or bypassing source and output policies.", "Global organization visibility", "Sharing definitions does not imply access to underlying data", "04-domain/resource-sharing"),
("Automatic Resource Versioning", "Propose automatic immutable revision snapshots for supported edits/publications, with authorized rollback as a new revision.", "Overwrite published definitions in place", "History supports auditability but snapshot mechanics need domain review", "04-domain/resource-versioning"),
("Hybrid Configuration Architecture", "Use PostgreSQL as operational authority and portable definitions as import/export inputs, never a second implicit live state store.", "Filesystem and database as competing authorities", "Operational concurrency requires a single authority", "05-subsystems/configuration-engine"),
("Portable Resource Definitions", "Use versioned apiVersion, kind, metadata and spec envelopes with secret references and scoped dependency references.", "Vendor database dumps as configuration packages", "Configuration must be portable without moving business data", "06-contracts/resource-schema"),
("Configuration as Code", "Permit reviewed resource definitions and comparisons; defer automatic GitOps reconciliation.", "Immediate bidirectional Git synchronization", "Portable configuration precedes reconciliation semantics", "05-subsystems/configuration-engine"),
("Resource Package Architecture", "Propose versioned manifests with dependency graph, reference mapping, conflict preview and staged authorized import.", "Blind bulk insertion of exported rows", "Import needs atomicity boundaries and policy-safe conflict handling", "06-contracts/resource-package-schema"),
("Hybrid Governed Query Architecture", "Provide semantic queries and optional governed SQL through the same policy and output enforcement path.", "Unrestricted SQL bypass or semantic-only platform", "Experts need controlled SQL without weakening governance", "05-subsystems/query-engine"),
("Query Workbench", "Provide semantic builder, SQL editor, history, saved queries, preview, plans and query-to-tool authoring.", "Separate ungoverned SQL console", "Interactive and published queries must share execution controls", "05-subsystems/query-workbench"),
("Analytical Trust Framework", "Attach freshness, quality, provenance, uncertainty and warnings under disclosure policies.", "Return data rows without quality context", "Consumers must distinguish verified, partial and stale results", "05-subsystems/analytical-trust-framework"),
("Analytical Result Envelope", "Deliver a common versioned result envelope with execution identity, schemas, provenance and pagination.", "Protocol-specific opaque result objects", "REST, MCP, UI and assistants need consistent evidence", "06-contracts/result-envelope"),
("Data Lineage and Impact Analysis", "Track source-to-revision-to-execution relationships and authorize lineage disclosure independently.", "Expose all source metadata to every result reader", "Traceability must not leak classified structure", "05-subsystems/analytical-trust-framework"),
("Configurable Result Quality Policy", "Support strict, best-effort and explicitly authorized previous-result fallback with visible quality status.", "Silently serve stale cached results", "Availability cannot misrepresent analytical correctness", "05-subsystems/analytical-trust-framework"),
("Optional Metric Certification", "Allow configured certification metadata without making certification a prerequisite for all metrics.", "Mandatory certification before any metric use", "Different organizations require different governance", "05-subsystems/metrics-engine"),
("Specialized Analytics Assistant", "Restrict assistant behavior to governed analytical tools and evidence-grounded answers.", "General-purpose autonomous agents", "Assistant scope follows the analytics-only boundary", "05-subsystems/analytics-assistant"),
("Multiple Analytical Assistants", "Support independently scoped assistant configurations without independent elevated execution identities.", "One global privileged assistant", "Departmental configuration must preserve caller permissions", "05-subsystems/analytics-assistant"),
("No-Code Analytics Assistant Studio", "Configure providers, context, tools, sharing and retention through validated UI resources.", "Source-code edits for each assistant", "Assistant authoring should not require deployment privileges", "09-frontend/assistant-studio"),
("Pluggable LLM Provider Architecture", "Adapt OpenAI-compatible, cloud, enterprise and local providers behind a governed provider port.", "Single mandatory hosted provider", "Sovereignty and provider availability differ by deployment", "05-subsystems/llm-provider-framework"),
("Governed Conversation and Memory", "Scope conversation history to authorized identities and tenants with configurable retention and consent for persistent memory.", "Global cross-user memory", "Conversation state can contain sensitive analytical results", "08-security/ai-security"),
("Evidence-Based AI Responses", "Require authoritative calculations from governed executions and cite accessible result references; never invent calculations.", "Treat LLM arithmetic as authoritative", "Business answers require verifiable analytical provenance", "05-subsystems/analytics-assistant"),
("Balanced MVP Strategy", "Deliver complete P0 governed analytical experience; keep BI, dashboards, scheduling and advanced features at declared P1/P2 priorities.", "Only backend MVP or all target features in first release", "User value and security must ship together without scope inflation", "12-mvp/mvp-scope"),
]


def adr_path(number: int) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", ADR_DATA[number - 1][0].lower()).strip("-")
    return f"ADR-{number:03d}-{slug}.md"


def adr_link(number: int, prefix: str = "../adr/") -> str:
    return f"[ADR-{number:03d}]({prefix}{adr_path(number)})"


def root_files() -> None:
    write("AGENTS.md", """# Coding agent instructions

This repository is an engineering foundation, not a working product. Implement only the explicitly requested phase after review.

## Required workflow

1. Read [architecture](docs/03-architecture/architecture-overview.md), relevant subsystem specifications, and applicable [ADRs](docs/adr/index.md) before changes.
2. Identify the owning bounded context, aggregate, contracts and requirement IDs. Respect [dependency rules](docs/13-development/dependency-rules.md).
3. Preserve Analytics-Only boundaries: no arbitrary shell/HTTP execution, operational source writes or general-purpose automation.
4. Enforce identity, organization/workspace isolation and policy at every entry point and execution boundary. Never bypass the policy engine or treat UI checks as enforcement.
5. Keep domain code independent of frameworks, ORM, protocols, execution libraries and LLM providers. No mandatory Oracle AI dependency.
6. Use explicit ports for cross-context access; never read another context's tables directly. Avoid premature microservices and unapproved dependencies.
7. Never expose raw secrets, include them in logs/configuration exports, or give plugins unrestricted execution or source credentials.
8. Follow versioned contracts; add security-critical tests including denied and cross-tenant cases. Maintain requirements traceability and documentation.
9. Propose/update ADRs for architectural changes. Distinguish accepted direction from proposed mechanics and unverified technology choices.
10. Do not silently change approved scope or product boundaries. Record unresolved questions in the [validation register](docs/13-development/open-issues-and-validation.md).
11. Never report unfinished features as implemented or unexecuted tests as passed. Report actual commands, results and limitations.
12. Preserve existing user-authored files and modifications, especially `resources/images/`. Investigate before replacing anything.
13. **Never execute `git commit` or `git push`.** If needed, provide PowerShell commands for the user to run. Do not stage files unless explicitly requested.

## Foundation checks

Run `python scripts/validate_foundation.py`. This validates documentation and draft contracts only, not production behavior. No dependencies, network services or infrastructure should be installed merely to populate scaffolding.
""")
    write("README.md", """# Enterprise AI Analytics Gateway

Independent, on-premise-first infrastructure for governed enterprise analytics. Oracle AI, BI platforms and external agents are optional consumers, not core dependencies.

**Status: engineering foundation only.** No backend, UI, connector, authentication service, runtime or deployment is implemented. Schemas and interfaces are draft specifications; this repository cannot yet run the product.

## Start here

- [Documentation index](docs/documentation-index.md)
- [Architecture](docs/03-architecture/architecture-overview.md) and [ADRs](docs/adr/index.md)
- [Balanced MVP scope](docs/12-mvp/mvp-scope.md) and [acceptance scenario](docs/12-mvp/mvp-acceptance-criteria.md)
- [Dependency-ordered roadmap](docs/13-development/development-roadmap.md)
- [Open issues and technology validation](docs/13-development/open-issues-and-validation.md)
- [Initialization report](docs/initialization-report.md)

## Validate the foundation

```powershell
python scripts/validate_foundation.py
```

Full schema validation additionally requires the development-only `jsonschema` package; see [contributing](CONTRIBUTING.md). No production dependencies are installed or locked yet. Existing images in `resources/` are user-owned reference material, not licensed sample data or releasable product assets.

## Product boundary

Read authorized sources, compute analytics, publish governed results/tools/events. Never mutate external operational records or provide arbitrary workflows, shell execution or HTTP tools. Writes to authorized internal analytical storage are permitted. Every data read, export, AI exposure and materialization is separately governed.

## Repository policy

No automated commit or push. Review the foundation before production implementation. No project license has been selected; do not infer open-source or redistribution permission from the repository's existence.
""")
    write("CONTRIBUTING.md", r"""# Contributing

Read [AGENTS.md](AGENTS.md) and the owning context specification before changing files. Foundation review is the gate before implementation. Propose changes with requirement IDs, affected contracts, threat analysis, tests and acceptance evidence. Do not introduce production dependencies until the relevant validation register item is resolved.

Use Python 3.12 for the standalone foundation tooling (local interpreter used during initialization; not a confirmed product runtime matrix). Optional validator setup, for a developer to execute after approving dependency acquisition:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r tooling/requirements-validation.txt
.\.venv\Scripts\python.exe scripts/validate_foundation.py --require-jsonschema
```

Run the validator, review changed Markdown, inspect proposed schema evolution and add positive/negative fixtures. Record actual results, never presumed passes. Do not run commit or push on the user's behalf. Images under `resources/` must remain unchanged and must not be published without review.

Dependency versions for production will be pinned with provenance, hashes and license/SBOM review after compatibility PoCs. The validation-only requirements file is not a production dependency lock.
""")
    write("SECURITY.md", """# Security policy

Status: design phase; there is no supported production release or established vulnerability response SLA. Do not deploy the scaffolding as a secure working platform.

Do not post credentials, raw enterprise data or exploitable details in public issues. Use an organization-approved private channel to repository administrators. A dedicated reporting address and disclosure process must be approved before release; absence of a private contact is a release blocker, not permission to publish sensitive reports.

All future reports should include affected version, isolated reproduction, tenant scope, impact and sanitized evidence. See [threat model](docs/08-security/threat-model.md) and [security testing](docs/08-security/security-testing.md). Secret references are not secrets; providers must authorize and resolve them at execution time.
""")
    write("CHANGELOG.md", "# Changelog\n\n## Unreleased\n\n- Added engineering foundation, architecture decisions, subsystem specifications, draft schemas, synthetic fixtures and validation tooling.\n- No production features or compatibility claims.\n")
    write(".gitignore", """# Secrets and local state
.env
.env.*
!.env.example
*.pem
*.key
*.p12
*.pfx
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
.mypy_cache/
.ruff_cache/
node_modules/
dist/
build/
coverage/
.coverage
*.log
.DS_Store
Thumbs.db
.idea/
.vscode/
*.sqlite*
*.duckdb*
.local/
# User-owned screenshots require separate publication review
/resources/images/
""")
    write(".editorconfig", "root = true\n\n[*]\ncharset = utf-8\nend_of_line = lf\ninsert_final_newline = true\nindent_style = space\nindent_size = 2\ntrim_trailing_whitespace = true\n\n[*.py]\nindent_size = 4\n")
    write(".env.example", "# Draft variable names only; no application currently consumes these.\n# Resolve secrets through an approved secret provider, not committed environment files.\nEAAG_ENVIRONMENT=local\nEAAG_LLM_ENABLED=false\nEAAG_DEFAULT_DENY=true\nEAAG_DEPLOYMENT_ID=synthetic-local\n# TLS, OIDC, database and secret-provider settings require design approval.\n")
    write("tooling/requirements-validation.txt", "# Development-only validator; not a production dependency matrix or lock.\njsonschema>=4.23,<5\n")


AREAS = {
"apps": {
"web-console": ("Browser UI for governed analytical authoring and exploration", "shared-ui and versioned REST contracts", "database, broker, secret provider and domain internals", "src/features/<context>, src/api, src/components; TypeScript/React baseline", "09-frontend/frontend-architecture", "P0 basic studios; BI/dashboard enhancements P1"),
"control-plane": ("Modular management API composition root and background-job host entry points", "application ports, domain and infrastructure adapters", "cross-context table access and inline analytical execution", "src/eaag_control_plane/{api,modules,adapters}; separate background-worker entrypoint", "03-architecture/control-plane", "P0; background jobs run as a separate process, not an extra microservice"),
"mcp-gateway": ("MCP protocol adapter over governed tool services", "application tool/execution ports and contracts", "direct source access, policy bypass and hardcoded business tools", "src/eaag_mcp_gateway/{transport,identity,handlers}", "05-subsystems/mcp-gateway", "P0; deployment may colocate protocol adapters without merging runtime authority"),
"query-runtime": ("Isolated query planning and execution host", "query-engine, execution-engine, policy and result ports", "control-plane ORM state and unrestricted source credentials", "src/eaag_query_runtime/{host,adapters,enforcement}", "05-subsystems/execution-runtime", "P0 single data plane"),
"analytics-worker": ("Isolated analytical and pipeline job execution host", "pipeline-engine, analytics-sdk, execution and result ports", "operational actions and unrestricted plugin imports", "src/eaag_analytics_worker/{host,nodes,adapters}", "05-subsystems/pipeline-engine", "P0 basic analytical nodes"),
"extension-runtime": ("Capability-restricted executable extension host", "extension-sdk contracts and brokered capability APIs", "unrestricted filesystem/network and raw source credentials", "src/eaag_extension_runtime/{host,broker,sandbox}", "05-subsystems/extension-framework", "Isolation design gate before any executable extension; third-party installation P2"),
"scheduler": ("Separate schedule evaluation process submitting authorized analytical jobs", "application scheduling/execution ports", "business automation or direct source execution", "src/eaag_scheduler/{host,dispatch,leases}", "05-subsystems/scheduling", "P1; directory documents future process, no runnable scheduler"),
},
"packages": {},
"extensions": {}, "schemas": {}, "examples": {}, "infrastructure": {}, "deployments": {}, "tests": {},
}

PACKAGE_ROLES = {
"domain": ("Pure bounded-context aggregates, value objects, domain services and events", "standard-library and reviewed value contracts only", "04-domain/domain-model"),
"contracts": ("Transport-neutral DTOs, versioned schemas and error/result definitions", "schema tooling only; no application/domain behavior", "06-contracts/contract-conventions"),
"application": ("Use cases, unit-of-work ports, authorization orchestration and context facades", "domain and contract ports", "03-architecture/component-architecture"),
"semantic-engine": ("Physical/logical/business semantic resolution and validation", "domain semantic and contract types", "05-subsystems/semantic-engine"),
"metrics-engine": ("Metric expression validation, grain and dimensional compatibility", "semantic ports and product expression types", "05-subsystems/metrics-engine"),
"query-engine": ("Normalize requests and compile engine-independent logical analytical representation", "semantic, metric and policy ports", "05-subsystems/query-engine"),
"pipeline-engine": ("Validate and plan typed analytical DAGs", "node contracts, domain and execution ports", "05-subsystems/pipeline-engine"),
"policy-engine": ("Central decision port, obligations and policy combining rules", "identity/resource attribute contracts", "05-subsystems/policy-engine"),
"execution-engine": ("Plan and job contracts plus engine adapter interfaces", "product logical representation and policy obligations", "06-contracts/execution-plan"),
"result-engine": ("Governed result normalization, quality and provenance assembly", "result contracts and policy port", "05-subsystems/result-management"),
"connector-sdk": ("Separate inbound source and outbound analytical destination interfaces", "contracts and brokered credential handles", "06-contracts/connector-contract"),
"analytics-sdk": ("Typed algorithm and pipeline-node authoring interfaces", "contracts and limited analytical capability handles", "06-contracts/analytical-node-contract"),
"extension-sdk": ("Manifest, lifecycle and isolated capability interfaces", "contracts only", "06-contracts/extension-manifest"),
"ai-provider-sdk": ("Provider-neutral LLM request/response and cancellation interfaces", "sanitized context and tool contracts", "06-contracts/llm-provider-contract"),
"bi-connector-sdk": ("Governed dataset/metric export adapter interfaces", "result and publication contracts", "05-subsystems/bi-connector-framework"),
"configuration-engine": ("Portable resource validation, dependency preview and import planning", "resource schemas and owning-context ports", "05-subsystems/configuration-engine"),
"shared-ui": ("Accessible presentational components and design tokens", "React and approved UI dependencies", "09-frontend/design-system"),
}


def scaffolding() -> None:
    for name, (purpose, allowed, doc) in PACKAGE_ROLES.items():
        AREAS["packages"][name] = (purpose, allowed, "framework/ORM/engine/provider imports in pure models; application internals from other contexts", f"src/eaag_{name.replace('-', '_')}/ with explicit public ports; shared-ui uses src/components and tokens", doc, "P0 specification only; adapter libraries remain provisional")
    entries = {
"extensions": ("data-connectors bi-connectors analytics-nodes llm-providers visualization-plugins industry-packs", "Approved versioned extension artifacts", "extension-sdk and category SDK", "ambient application privileges", "manifest, contracts, sandbox tests and signed artifacts", "05-subsystems/extension-framework", "First-party SQL connectors P0; BI P1; marketplace/packs P2"),
"schemas": ("resources semantic query pipeline tools policies results extensions events", "Draft versioned machine-readable analytical contracts", "JSON Schema 2020-12 local references", "runtime code, credentials or undocumented compatibility promises", "strict *.schema.json plus schema-specific examples", "06-contracts/contract-conventions", "Draft only; structural validation is not authorization"),
"examples": ("resources semantic-models metrics pipelines mcp-tools policies sample-data", "Synthetic reference configurations and fixtures", "local schemas and documented resource references", "real credentials, production URLs or business records", "JSON fixtures with explicit schema mapping; sample-data is synthetic only", "06-contracts/resource-schema", "Design examples, not runnable product configuration"),
"infrastructure": ("docker database message-broker object-storage secrets observability kubernetes", "Infrastructure design and future deployment adapters", "approved pinned infrastructure after PoCs", "production defaults or public exposed services without review", "reviewed templates, health probes, policy and recovery tests", "10-infrastructure/deployment-strategy", "No infrastructure provisioned; Kubernetes future only"),
"deployments": ("local on-premise air-gapped cloud", "Environment-specific packaging and operational runbooks", "versioned infrastructure definitions and approved artifacts", "embedded secrets and untested deployment claims", "inventory, config validation, installation, upgrade and rollback runbooks", "03-architecture/deployment-architecture", "On-premise P0; air-gap target validated separately; cloud future"),
"tests": ("unit integration contract security performance end-to-end fixtures", "Executable acceptance evidence at the named test layer", "test fixtures, public contracts and layer-specific adapters", "live customer data and unapproved production access", "positive and denial cases linked to stable requirement IDs", "11-testing/testing-strategy", "Only foundation validation exists; behavioral tests pending implementation"),
}
    for group, (names, *settings) in entries.items():
        for name in names.split():
            AREAS[group][name] = tuple(settings)
    for group, items in AREAS.items():
        write(f"{group}/README.md", f"# {title(group)}\n\nStatus: engineering foundation only.\n\n" + "\n".join(f"- [{name}]({name}/README.md): {settings[0]}." for name, settings in items.items()) + "\n\nSee [dependency rules](../docs/13-development/dependency-rules.md). No runnable services are created by these directory boundaries.")
        for name, (purpose, allowed, forbidden, layout, doc, status) in items.items():
            write(f"{group}/{name}/README.md", f"""# {title(name)}

## Purpose and responsibilities

{purpose}. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: {allowed}. Forbidden: {forbidden}. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

{layout}. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

{status}. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/{doc}.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
""")
    for group in ("apps", "packages", "extensions"):
        write(f"{group}/AGENTS.md", f"""# {title(group)} agent scope

The root [AGENTS.md](../AGENTS.md) applies, including the prohibition on commit and push.

Before implementation read each directory README and owning subsystem. {'Application hosts compose adapters and must not own business invariants or run risky work in management request handlers.' if group == 'apps' else 'Keep domain and planning models pure, use ports for external effects, and do not import application hosts.' if group == 'packages' else 'Require reviewed manifests, integrity verification and enforced sandbox capabilities before loading executable extensions.'}

Add dependency-boundary and tenant-denial tests for every new entry point. Schemas, capability manifests and UI visibility are not substitutes for runtime policy enforcement. No dependencies may be acquired merely to populate scaffolding.
""")
    write("scripts/README.md", "# Scripts\n\nFoundation validation tools only; use the standard library except optional JSON Schema validation. Never perform Git commits/pushes or provision infrastructure. Keep scripts read-only unless their explicit documented purpose is generation. Run from any directory via an explicit script path. See [validation strategy](../docs/11-testing/contract-testing.md).")
    write("tooling/README.md", "# Tooling\n\nThe one-shot initializer generates this engineering foundation and refuses to replace differing existing content. Do not use it as an ongoing documentation compiler after hand edits. The validator is the maintained check entry point. Validation dependencies are development-only, not an approved product stack. No tools may stage, commit or push files. See [standards](../docs/13-development/development-standards.md).")


def adrs() -> None:
    proposed = {36, 37, 38, 41, 45}
    lines = ["# Architecture decision index", "", "Accepted denotes direction explicitly requested by the project brief, not tested implementation or library approval. Proposed records refine lifecycle/publication/versioning/package mechanics; they do not impose a universal lifecycle or human approval.", "", "| ID | Decision | Status |", "|---|---|---|"]
    for n, (name, decision, alternative, rationale, spec) in enumerate(ADR_DATA, 1):
        status = "Proposed" if n in proposed else "Accepted"
        related = sorted({1, 14, 20, 59, max(1, n - 1)} - {n})
        mvp = "P2 target boundary; do not add marketplace or advanced monitoring implementation to P0." if n in {15, 25} else "P1 BI integration; P0 must still deny unauthorized exposure even without an export adapter." if n == 17 else "P0 uses the minimum form necessary for the Balanced MVP; advanced algorithms, federation across engines, lineage visualization, import/export and BI features remain P1/P2 as scoped."
        write(f"docs/adr/{adr_path(n)}", f"""# ADR-{n:03d}: {name}

- **ID:** ADR-{n:03d}
- **Title:** {name}
- **Status:** {status}

## Context

Enterprise AI Analytics Gateway is an independent, governed analytical platform. This decision addresses {name.lower()} without extending the analytics-only boundary or assuming unverified infrastructure behavior.

## Problem statement

How should {name.lower()} preserve explicit ownership, deployability and authorization while avoiding {alternative.lower()}?

## Decision

{decision}
{'The direction is requested, but these detailed mechanics require review before schema/database implementation. Mandatory uniform lifecycle and mandatory human approval are explicitly rejected.' if status == 'Proposed' else 'Acceptance applies to the architectural direction, not to particular dependency versions, operational targets or protocol certification.'}

## Considered alternatives

- {alternative}: rejected because it conflicts with the stated product constraint or increases coupling.
- Defer the boundary until implementation: rejected because contracts and security reviews need a stable owner now.

## Decision rationale

{rationale}. The specification linked below defines responsibilities and reviewable acceptance evidence.

## Positive consequences

- Explicit contracts make {name.lower()} independently reviewable.
- Ownership and execution authority remain traceable across REST, MCP, UI and optional assistants.

## Negative consequences

- Requires contract, migration and negative-test maintenance rather than relying on framework defaults.
- Adds review work at integration boundaries; not all target capabilities ship in P0.

## Implementation constraints

Follow the owning context's ports and transaction boundaries. No production code is authorized by this ADR alone. Use immutable executable revision references where applicable, do not access another context's tables, and resolve technology PoCs before selecting adapters.

## Security implications

Recheck tenant, resource, source and output authorization when authority crosses a process or protocol. A reference, publication, shared definition or tool manifest cannot grant extra privileges. Fail closed if policy obligations cannot be enforced.

## MVP impact

{mvp}

## Related ADRs

{', '.join(adr_link(x, '') for x in related)}.

## Related technical specifications

- [Authoritative specification](../{spec}.md)
- [P0 acceptance](../12-mvp/mvp-acceptance-criteria.md)

## Open issues

Review adapter-specific behavior and acceptance evidence in the [technical validation register](../13-development/open-issues-and-validation.md). {'Snapshot triggers, concurrency and domain-specific publication semantics remain proposed.' if status == 'Proposed' else 'No package version, performance target or protocol compatibility is inferred from this decision.'}
""")
        lines.append(f"| [ADR-{n:03d}]({adr_path(n)}) | {name} | {status} |")
    write("docs/adr/index.md", "\n".join(lines))
    write("docs/adr/README.md", "# Architecture Decision Records\n\nRead the [complete index](index.md). Preserve identifiers ADR-001 through ADR-059. Change status through explicit review, preserve rationale, and supersede decisions rather than erasing history. No historical meeting or date is asserted. Accepted architectural direction is not proof of implementation. Lifecycle details in ADR-036/037/038, automatic revision mechanics in ADR-041 and package mechanics in ADR-045 remain Proposed. Governance never implies mandatory approval for all resources.")


# Each subsystem record: requirement prefix, owner, purpose, input, output, invariants,
# failure behavior, P0/P1/P2 scope, ADRs, domain nouns.
SUBSYSTEMS = {
"identity-management": ("IDENT", "Identity Management", "Authenticate users and service accounts with local platform identity and pluggable enterprise OIDC integration", "issuer-bound identity token or approved local login", "verified principal and membership references", "Validate issuer, audience, expiry and replay protection; never accept caller-supplied tenant headers as authority", "Reject invalid sessions; identity-provider outages never create anonymous access", "P0 authentication and service identities; enterprise provider matrix requires validation", [7,20], "Identity, ServiceAccount, Session"),
"organization-management": ("ORG", "Organization Management", "Manage organizations, memberships, groups and organization-scoped shared resources", "authorized organization creation or membership command", "organization identity and versioned membership change", "Only platform-authorized principals create organizations; bootstrap cannot permit public self-enrollment", "Roll back conflicting membership writes and retain audit intent", "P0 organization and membership administration", [7,35,39], "Organization, OrganizationMembership, Group"),
"workspace-management": ("WORK", "Organization Management", "Manage workspace membership, scoped resources and controlled use of organization-shared definitions", "organization-authorized workspace command", "workspace definition and scoped membership", "Workspace organization is immutable; workspace preferences cannot relax organization policies", "Deny cross-organization references even for known resource identifiers", "P0 workspace creation, membership and scoped navigation", [7,39,40], "Workspace, WorkspaceMembership, SharingGrant"),
"connector-framework": ("CONN", "Data Connectivity", "Manage inbound read-only connections and separate outbound analytical destinations", "connector type, endpoint configuration and secret reference", "capabilities, connection health and permitted discovery requests", "Connection creation grants no discovery/read rights; connector capabilities constrain but do not grant authorization", "Sanitize driver errors; timeout or revoke unusable handles; never retry mutations", "P0 PostgreSQL, SQL Server and Oracle Database adapters after dialect/driver PoCs; P1 MySQL/MariaDB/files", [18,19], "Connection, ConnectorDefinition, CapabilitySet"),
"intelligent-discovery": ("DISC", "Data Catalog", "Discover metadata and optional profiling/classification under independently authorized operations", "connection reference and explicit discovery operation", "catalog proposals and confidence-labelled findings", "Metadata, samples, profiles, sensitive detection, AI suggestions and LLM metadata/sample exposure each require separate permissions", "Return partial discovery with visible warnings; no automatic LLM fallback", "P0 permission-driven metadata discovery; P1 intelligent suggestions", [18,19], "DiscoveryRun, DiscoveryScope, ClassificationFinding"),
"data-catalog": ("CAT", "Data Catalog", "Own discovered source assets, schemas, relationships, freshness and schema-change records", "scoped discovery observations", "catalog asset revisions and source mapping references", "Catalog visibility is separately filtered; schema changes invalidate incompatible mappings without silently rewriting models", "Mark missing assets unavailable and report drift; preserve prior revisions for provenance", "P0 source/table/column catalogue and basic relationship metadata", [18,50], "CatalogAsset, SchemaObservation, Relationship"),
"semantic-engine": ("SEM", "Semantic Modeling", "Validate product-owned physical, logical and business models and resolve pinned shared dependencies", "three-level semantic definition and revision references", "validated semantic graph and typed logical expressions", "Enforce entity grain, cardinality, compatible mappings, acyclic dependencies and source authorization; AI suggestions are drafts only", "Reject ambiguous joins or missing revisions with actionable model diagnostics", "P0 visual models and core validations; advanced cross-source federation is not promised", [6,8,31], "SemanticModel, Entity, Attribute, Relationship, BusinessConcept"),
"metrics-engine": ("METRIC", "Business Metrics", "Define business measures, dimensions, formulas, time behavior and optional certification", "semantic revision, expression, grain and filters", "validated metric revision and logical calculation", "Metric dependencies must be acyclic and grain-compatible; no provider SQL or LLM arithmetic defines authoritative metric semantics", "Reject incompatible aggregation and division rules rather than inventing totals", "P0 validated metrics and aggregation; certification optional; advanced time semantics require review", [8,31,52], "Metric, Formula, Grain, Certification"),
"query-engine": ("QUERY", "Analytical Query", "Compile semantic queries and governed read-only SQL into authorized engine-independent plans", "semantic request or parameterized SQL with caller context", "logical representation, execution plan and job request", "SQL requires dialect AST checks, safe-function allowlists, read-only credentials, binding, source restrictions and quotas; SQL is off by default for external AI", "Unsupported or unenforceable operations fail closed; never downgrade to ungoverned native SQL", "P0 semantic and governed SQL execution; engine routing begins with native pushdown", [31,46], "QueryRequest, LogicalRelation, ExecutionPlan, SavedQuery"),
"query-workbench": ("QWB", "Analytical Query", "Offer semantic building, SQL editing, dataset exploration, history, previews, plans and query-to-tool conversion", "authorized user query draft", "governed execution request or saved-query/tool draft", "Browser has no direct source access; preview and explain require policy and metadata disclosure checks", "Preserve unsaved text on execution error; hide unavailable resources without leaking names", "P0 basic editor, builder, history, saved queries and permitted plan inspection", [47,46], "SavedQuery, QueryHistory, QueryDraft"),
"analytics-engine": ("ANALYTICS", "Execution Management", "Route typed analytical operations through product plans and approved engine adapters", "logical analytical representation and capability requirements", "engine-specific plan with governed output", "Domain types never import DuckDB, Polars or Ibis; routing considers location, freshness, cost, capabilities and sovereignty", "Reject unsupported operators; do not copy source data to another engine without explicit permission", "P0 engine interface/native execution; statistical/forecasting nodes P1 and advanced ML P2", [9,31], "EngineCapability, RoutingDecision, AlgorithmVersion"),
"pipeline-engine": ("PIPELINE", "Analytics Pipeline", "Validate and execute typed declarative analytical DAGs", "pipeline revision, parameters and node contracts", "topological plan, job graph and governed structured result", "Reject cycles, missing edges, incompatible port schemas and operational nodes; parallelize only independent authorized branches", "Cancel descendants after required input failure; visibly label partial output only if quality policy permits", "P0 Dataset Input, Semantic Query, Metric Input, Filter, Select Columns, Join, Aggregate, Sort, Calculate, Chart and Structured Output", [13,14], "Pipeline, Node, Edge, PortSchema, PipelineRun"),
"analytics-pipeline-studio": ("PSTUDIO", "Analytics Pipeline", "Author typed analytical graphs visually and publish validated revisions as tools", "node palette, graph edits and execution parameters", "pipeline draft, validation diagnostics and run reference", "React Flow serializes product DSL rather than library state as the canonical definition; server validates all edges", "Keep invalid graphs editable but non-publishable; map validation errors to nodes", "P0 basic node palette, graph editing, run inspection and pipeline-to-tool publication", [13,11], "PipelineDraft, NodeDiagnostic, GraphLayout"),
"execution-runtime": ("EXEC", "Execution Management", "Run immutable jobs in isolated query/analytics processes with current policy enforcement", "job envelope, pinned revisions and short-lived scoped execution identity", "state transitions, result reference and sanitized failure", "Resolve current authorization at dispatch and result delivery; enforce time, row, memory, CPU and network limits; tokens are audience-bound", "Lease/retry rules prevent duplicate side effects; cancellation propagates to drivers and cleans temporary artifacts", "P0 isolated query and analytics workers plus separate background jobs; scheduler P1", [22,26], "ExecutionJob, Lease, ExecutionAttempt, Cancellation"),
"result-management": ("RESULT", "Result Management", "Store, page and disclose structured analytical results, artifacts and provenance", "validated output batch and execution provenance", "Analytical Result Envelope or scoped artifact reference", "Result/cursor/cache keys include organization, workspace, caller policy context, revisions and freshness; reauthorize every read", "Expired or revoked results are unavailable; never serve another user's cached permissions", "P0 structured results, tables/charts and basic provenance; managed datasets P1", [49,51], "AnalyticalResult, Artifact, PageCursor, RetentionPolicy"),
"analytical-trust-framework": ("TRUST", "Result Management", "Make data freshness, completeness, quality, provenance and uncertainty inspectable", "source timestamps, revisions, checks and algorithm metadata", "quality status, warnings and authorized provenance view", "Strict fails required checks; best effort labels limitations; previous-result fallback requires current authorization and visible staleness", "Missing freshness is unknown, never current; redact lineage without suppressing quality warnings", "P0 basic provenance and explicit quality status; lineage visualization and advanced statistics P1", [48,49,50,51], "QualityAssessment, LineageEdge, Uncertainty, Warning"),
"mcp-gateway": ("MCP", "AI Tool Management", "Expose multiple logical authorized MCP endpoints without physical server per endpoint", "MCP request with consumer identity and logical endpoint", "filtered tool catalogue and governed tool results", "Authorize discovery and every invocation; bind workspace, consumer/model restrictions, tool revisions and result limits; never expose arbitrary HTTP/shell/write tools", "Protocol errors reveal no hidden tool names; reject stale publication or unsupported negotiated behavior", "P0 dynamic tools and multiple logical endpoints; protocol/SDK version must pass compatibility gate", [10,11,12], "MCPEndpoint, ConsumerBinding, ToolInvocation"),
"dynamic-tool-registry": ("REG", "AI Tool Management", "Resolve generic, semantic, approved-domain, pipeline and plugin tools from pinned publications", "publication and caller/endpoint context", "authorized stable tool descriptors", "Tool schema is derived from approved source revision; discovery caches vary by tenant and policy; publication does not grant source data access", "Remove revoked tools immediately from callable resolution; deny missing revisions", "P0 generic/semantic/saved-query/pipeline tool definitions; approved plugin categories future", [10,12], "ToolDescriptor, RegistrySnapshot, PublicationBinding"),
"ai-tool-management": ("TOOL", "AI Tool Management", "Create no-code analytical tools with typed inputs, outputs, limits and exposure policies", "authorized semantic/metric/query/pipeline reference and schemas", "tool draft and authorized immutable publication", "Required permissions are additional constraints, not grants; no arbitrary executable bodies; mandatory security validation in all publishing modes", "Reject source changes incompatible with output contract; require explicit new revision", "P0 tool authoring, validation, publication and endpoint binding", [10,11,38], "AnalyticalTool, ToolRevision, ToolPublication"),
"bi-access-gateway": ("BI", "BI Integration", "Expose authorized analytical data to approved BI consumers without claiming untested protocol support", "BI identity, publication and requested access mode", "governed dataset, metric export or extraction job", "Read, export, extract and downstream cache permissions are distinct; native semantic integration is not equivalent to dataset export", "Deny unsupported protocols and unauthorized extracts; revoke refresh credentials on publication removal", "P1 basic BI access; P0 must fail closed for absent/unauthorized BI exposure", [17,20], "BIPublication, Extraction, RefreshGrant"),
"bi-connector-framework": ("BICONN", "BI Integration", "Adapt Power BI, Tableau, Superset, Metabase, Qlik, Excel and future consumers through verified contracts", "published analytical dataset or metric plus destination capability", "consumer-specific export/refresh receipt", "REST, SQL, OData, ODBC/JDBC and Flight SQL are candidates, not implemented compatibility; each adapter needs identity and downstream policy tests", "Surface partial transfer state without marking refresh complete; sanitize destination failures", "P1 first tested adapter; advanced BI protocols P2", [17,33], "BIConnectorDefinition, ExportCapability, RefreshResult"),
"analytics-assistant": ("ASSIST", "AI Assistant", "Provide configurable specialized assistants that answer through governed analytical tools", "user conversation, assistant revision and authorized context", "evidence-grounded response, result references and visualization", "Effective authority is the intersection of caller permissions and assistant restrictions; LLM calculations are not authoritative; retrieved content is untrusted", "Provider outage leaves non-AI analytics usable; missing evidence produces a limitation, not fabricated facts", "P0 basic assistants, chat, governed tools, retention and sharing; advanced memory P2", [3,53,54,57,58], "Assistant, Conversation, Message, EvidenceReference"),
"llm-provider-framework": ("LLM", "AI Assistant", "Provide provider-neutral LLM adapters with independently governed outbound metadata and data exposure", "approved prompt context, provider reference, model and allowed tools", "normalized messages, usage, tool-call proposals and cancellation state", "Allow only configured provider destinations; use secret references; provider tool calls are proposals requiring normal authorization", "Bound retries and context size; refuse an unapproved provider fallback", "P0 pluggable interface plus one validated adapter; no mandatory hosted provider", [4,56], "ProviderDefinition, ModelConfiguration, ExposureDecision"),
"analytics-workspace": ("UX", "Result Management", "Present exploration, conversations, tables, charts, metric cards and saved analyses", "authorized resource selections and result references", "interactive analytical view and governed sharing", "Chart payloads obey the same output policy as tables; export is separately authorized; do not render tool/LLM text as trusted HTML", "Display stale/partial/unknown freshness prominently; revoked results clear local state", "P0 tables, charts, saved analyses and history; dashboard builder P1", [16,49], "SavedAnalysis, VisualizationSpec, ResultView"),
"monitoring-engine": ("MON", "Intelligence Monitoring", "Evaluate metric/dataset thresholds, trends, anomalies and forecasts to produce analytical events", "monitor revision and authorized analytical evaluation", "monitor evaluation and governed event candidate", "Monitoring does not send operational emails/SMS or mutate records; scheduled identities must retain access at evaluation time", "Deduplicate repeated conditions and expose missed evaluations; no silent catch-up without limits", "P1 scheduled analytical execution; continuous/anomaly/forecast monitoring P2", [15,14], "Monitor, Evaluation, Threshold, EventCandidate"),
"scheduling": ("SCHED", "Execution Management", "Dispatch scheduled analytical work from an isolated scheduler process", "schedule, time zone and pinned analytical target", "idempotent job submission", "Acquire a scoped lease; reauthorize owner/service identity at firing; timezone/DST and misfire semantics must be explicit", "Bound catch-up and retry; do not run the same occurrence twice logically", "P1; P0 on-demand execution only", [15,26], "Schedule, Occurrence, DispatchLease"),
"analytical-events": ("EVENT", "Intelligence Monitoring", "Publish classified analytical events to authorized external consumers", "event candidate, subscription and delivery policy", "governed event envelope and delivery receipt", "Filter payload by recipient; authorize publish and delivery separately; configured webhooks are not arbitrary user HTTP nodes", "Use deduplication key, bounded exponential retry and dead-letter state; do not assume exactly-once delivery", "P2 monitoring event delivery; integration contract drafted now", [2,15], "AnalyticalEvent, Subscription, DeliveryAttempt"),
"policy-engine": ("POLICY", "Data Governance", "Evaluate RBAC, ABAC, resource, tenant, data, execution and output constraints centrally", "verified subject, action, resource and trusted environment attributes", "permit/deny with versioned mandatory obligations", "Default deny; explicit deny wins; organization constraints cannot be relaxed by workspace/user; unknown attributes or unsupported obligations deny", "Policy service failure denies protected work; do not reuse expired permit decisions", "P0 basic central policy abstraction and tested evaluator; OPA remains candidate", [20,21,39], "Policy, Decision, Obligation, PolicyVersion"),
"visual-policy-designer": ("PDESIGN", "Data Governance", "Author policies visually with explainable simulation and controlled publication", "typed rule edits and synthetic subject/resource examples", "validated policy draft and sanitized decision explanation", "Client simulations do not grant rights; policy editors cannot self-grant prohibited roles; organization restrictions remain authoritative", "Reject unknown actions, ambiguous combining rules and malformed row predicates", "P0 basic policy management; sophisticated visual composition future without replacing runtime checks", [20,21], "PolicyDraft, Simulation, ValidationDiagnostic"),
"extension-framework": ("EXT", "Extension Management", "Manage manifests, compatibility, integrity, installation and isolated capability grants", "signed package candidate and approved installation request", "installation state and restricted runtime capability handles", "Manifest declarations are not enforcement; executable code has deny-by-default network/filesystem/CPU/memory and brokered source access, not raw credentials", "Reject missing integrity or incompatible API; quarantine failing extensions; rollback only to approved artifacts", "P0 first-party adapter boundaries and isolation; third-party installation/marketplace P2", [24,31], "Extension, Manifest, Installation, CapabilityGrant"),
"private-marketplace": ("MARKET", "Extension Management", "Distribute approved private extensions with controlled updates and rollback", "approved artifact provenance and organization trust rules", "versioned private catalogue and installation proposal", "No public marketplace or automatic trust from registry presence; signer and dependency provenance must be verified", "Quarantine revoked artifacts and block new installations; report affected existing deployments", "P2, not a P0 registry service", [24,25], "RegistryEntry, Approval, TrustRoot"),
"industry-packs": ("PACK", "Configuration Management", "Package domain models, metrics, glossary, pipelines, tools, monitors and dashboards without core forks", "resource package and approved optional extensions", "previewed domain configuration installation", "Industry rules remain in versioned packs; pack references never override tenant policies or install executable code implicitly", "Report incompatible dependencies and leave state unchanged until authorized import", "P2 packs; resource package contract P1 export/import foundation", [24,45], "IndustryPack, PackDependency, ImportPreview"),
"configuration-engine": ("CONFIG", "Configuration Management", "Validate portable definitions and plan imports against authoritative PostgreSQL state", "versioned JSON/YAML resource definitions with apiVersion/kind/metadata/spec", "preview, dependency mapping, conflict report and authorized application plan", "Never export credentials, tokens, private keys or raw data; validate all referenced owners and publishing policies; imports do not bypass context commands", "Fail preflight on missing/cyclic dependencies; document per-context transaction boundaries and compensation before bulk apply", "P0 draft schemas/revision foundations; configuration import/export P1; GitOps future", [42,43,44,45], "ResourcePackage, ImportPlan, Conflict, ReferenceMapping"),
"deployment-management": ("DEPLOY", "Deployment Management", "Describe and operate independently released dedicated enterprise deployments", "approved inventory, artifacts and non-secret settings", "deployment status, compatibility checks and operator runbooks", "Single data plane in P0; data/control/log/result locality is policy-governed; no required cloud licensing or telemetry call for air-gap", "Block incompatible upgrade and preserve recoverable state; no asserted RPO/RTO before approved targets and restore tests", "P0 on-premise deployment; multi-data-plane and Kubernetes future", [1,22,23], "Deployment, DataPlaneRegistration, UpgradePlan"),
"audit-and-observability": ("AUDIT", "Audit Management / Observability", "Record security-relevant facts separately from sanitized operational telemetry", "decision, mutation, execution and delivery events", "tamper-evident audit record and scoped telemetry", "Audit captures actor, tenant, action, resource, revision, outcome, decision ID and correlation; omit raw SQL parameters, rows, prompts and secrets by default", "Mandatory audit loss blocks protected mutations/publications; authorized bounded spool behavior for executions requires explicit policy", "P0 audit and essential metrics/traces; advanced dashboards evolve later", [20,48], "AuditRecord, TraceContext, RedactionRule"),
}


def subsystems() -> None:
    for slug, (code, owner, purpose, inp, out, rules, failure, scope, related, nouns) in SUBSYSTEMS.items():
        write(f"docs/05-subsystems/{slug}.md", f"""# {title(slug)} specification

Status: draft implementation specification; no production implementation exists.

## 1. Purpose

{purpose}.

## 2. Scope

{scope}. Interfaces are logical contracts until adapter and compatibility tests are completed.

## 3. Out of scope

General-purpose automation, arbitrary code/HTTP execution, external operational writes and privileges derived from AI output. Advanced capabilities outside the stated priority cannot become implicit P0 dependencies.

## 4. Responsibilities

Accept {inp}; validate caller scope and domain invariants; produce {out}. Own this behavior behind an explicit application facade, not behind cross-context table access.

## 5. Domain ownership

Owning bounded context: **{owner}**. Its aggregate roots own mutable definitions and enforce local invariants. See [context inventory](../04-domain/bounded-contexts.md) for repositories and transaction boundaries. UI/protocol adapters do not own these aggregates.

## 6. Dependencies

Use verified identity, organization/workspace membership, central policy, revision resolution and audit ports. Cross-context reads use owning facades and pinned references. Follow [dependency rules](../13-development/dependency-rules.md); no framework/engine/provider types enter domain models.

## 7. Actors

Authorized workspace members and service accounts invoke allowed operations; administrators configure policy within their own authority. MCP, BI, assistant and UI adapters carry the original verified caller, not an implicitly privileged system identity.

## 8. Functional requirements

- **FR-{code}-001:** {purpose}; accept only {inp} and return {out}.
- **FR-{code}-002:** {rules}.
- **FR-{code}-003:** Reject unavailable or unauthorized referenced revisions before execution/publication and record the scoped outcome without disclosing hidden resource details.

## 9. Non-functional requirements

Bound request size, concurrency, retries and execution duration using approved deployment quotas. Propagate correlation and cancellation. Targets are unvalidated until [capacity and SLO review](../13-development/open-issues-and-validation.md), not invented guarantees.

## 10. Domain model

Primary concepts: {nouns}. Use stable IDs, owning organization, optional workspace, optimistic version and explicit immutable revision references where applicable. Definition, revision, publication and execution are distinct concepts, not a universal shared table.

## 11. Internal components

An application handler coordinates a domain validator, an owning repository/unit-of-work, a policy decision/enforcement adapter and an audit/outbox adapter. Runtime effects use scoped ports. Host-specific parsing and serialization remain outside the domain.

## 12. Interface contracts

Input: {inp}. Output: {out}. Use [contract conventions](../06-contracts/contract-conventions.md), [errors](../06-contracts/error-contract.md) and [resource references](../06-contracts/resource-schema.md). Transport details are in the [API conventions](../07-api/api-conventions.md). Unknown fields, invalid types and unenforceable obligations are rejected.

## 13. Execution flows

1. Resolve verified principal and tenant/workspace context.
2. Check action/resource/source policies and required independent exposure permissions.
3. Load pinned dependencies through context facades; validate {nouns.split(',')[0].lower()} invariants.
4. Execute the local use case or submit a scoped isolated job.
5. Recheck output policy, persist owned state/result and record audit/outbox facts.

## 14. Authorization requirements

Default deny; permission is the intersection of membership, resource grants, source rights and organization constraints. Read is not export or AI exposure. Reauthorize at execution and delivery; a published resource, assistant or sharing grant cannot increase the caller's authority.

## 15. Validation rules

{rules}. Also validate scope consistency, revision existence, optimistic version and quota bounds before accepting effects. JSON Schema validates shape, not referential integrity or authorization.

## 16. Error handling

{failure}. Use stable error codes, sanitized details and a correlation ID. Non-disclosing not-found responses may substitute for forbidden when enumeration is a risk. No raw driver exception or secret-bearing configuration is returned.

## 17. Audit requirements

Record actor, organization/workspace, action, resource/revision, decision ID, outcome and correlation. Record privileged changes and denial events. Never log secrets, raw samples or prompts by default. See [audit security](../08-security/audit-security.md).

## 18. Observability requirements

Emit low-cardinality success/denial/failure/cancellation counters and duration traces for this context. Partition access to telemetry; use internal correlation IDs rather than raw tenant names as public labels. Audit and debug telemetry have separate retention and access rules.

## 19. Failure scenarios

Test policy unavailability, revoked membership, missing revision, stale optimistic version, dependency timeout and output-denial after work starts. {failure}. No failure may fall back to a broader identity or unapproved data destination.

## 20. Testing strategy

Unit-test invariants for {nouns}; contract-test the input/output and sanitized errors; integration-test owning repository and policy ports. Add cross-organization, cross-workspace, revoked-access, malformed-input and unavailable-dependency cases. See [testing strategy](../11-testing/testing-strategy.md).

## 21. Acceptance criteria

- **AC-{code}-001:** An authorized scoped fixture satisfying the invariants produces {out}; result references resolve only under current authorization.
- **AC-{code}-002:** The same request with foreign tenant, missing permission, invalid revision or forbidden exposure produces no protected data/effect and a sanitized audited denial.
- **AC-{code}-003:** A dependency or validation failure follows the documented error behavior without silently expanding authority or reporting incomplete work as complete.

## 22. MVP scope

{scope}. P0 release gates are defined centrally in [MVP acceptance](../12-mvp/mvp-acceptance-criteria.md); tests for P1/P2 contexts are design specifications, not P0 feature gates.

## 23. Future capabilities

Extend the same context facade and versioned contracts rather than adding protocol-specific domain logic. Distributed data planes, advanced analytics and industry packs must preserve scoped authority and provenance.

## 24. Related ADRs

{', '.join(adr_link(n) for n in related)}.

## 25. Open technical questions

Before coding, resolve adapter behavior, bounds and review evidence relevant to {slug} in the [validation register](../13-development/open-issues-and-validation.md). Any change to the declared scope or invariants requires a linked ADR update rather than an undocumented implementation assumption.
""")


if __name__ == "__main__":
    raise SystemExit("Initialization is assembled by tooling/build_foundation.py; do not invoke this module directly.")
