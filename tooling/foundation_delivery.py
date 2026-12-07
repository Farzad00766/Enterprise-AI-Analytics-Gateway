"""Frontend, infrastructure, testing, roadmap and diagram design material."""
from __future__ import annotations

from initialize_foundation import SUBSYSTEMS
from build_foundation import put, narrative


def frontend() -> None:
    narrative("09-frontend", {
"frontend-architecture": """## Composition

TypeScript/React/Vite baseline with feature folders aligned to contexts, generated/reviewed API DTOs, shared presentational UI and route-level capability loading. Tailwind/shadcn/ui, React Flow, Monaco and ECharts are provisional component choices pending license/version/accessibility tests.

Browser is untrusted: no source credentials, direct database access or authoritative policy evaluation. Server validates every draft/publication/execution. Keep business formulas in product DSL, not component callbacks. Test keyboard interaction, validation mapping and tenant switches.""",
"navigation-architecture": """## Route hierarchy

Platform → organization selector → workspace selector → Catalog, Semantic Studio, Metrics, Query Workbench, Pipeline Studio, Tools/MCP, Assistant and Analytics. Governance and deployment settings require their own scope; P1 BI/dashboard and P2 monitoring/marketplace routes remain hidden/disabled until implemented.

Scope changes cancel outstanding requests and clear query/result/conversation caches. Deep links revalidate membership and resource access. Hidden navigation is usability, not security. Test stale tabs and cross-organization back-button history.""",
"design-system": """## Components and constraints

Provide accessible forms, tables, dialogs, graph controls, diagnostic panels, status badges and chart legends. Use tokens for spacing, typography, focus, contrast and severity. Display stale/partial/unknown freshness in text, not color alone. Respect keyboard/screen-reader access and reduced motion.

shadcn/ui/Tailwind/ECharts are candidates, not an installed design system. Validate licenses, chart accessibility and large-table behavior. Render untrusted markdown/content safely; raw HTML from models/tools is forbidden. Shared components never make authorization decisions.""",
"application-state": """## State ownership

Server owns identity, memberships, policy, revisions and job/result state. Client stores transient editor drafts, selection, layout and scoped server-query caches. Separate editable drafts from immutable published snapshots. Avoid persisting sensitive results or conversation content to browser storage by default.

Use organization/workspace/subject/policy context in cache keys; cancel and evict on scope or identity changes. Optimistic editing needs version/conflict handling; do not optimistically mark a resource published or grant a permission. Poll/stream jobs with cancellation and sanitized errors.""",
})
    studios = {
"connector-studio": ("Data Connectivity", "Connection form, secret-reference picker, safe test status and permission-specific discovery controls", "Never display raw DSN/credential; separate sample/profile/LLM exposure toggles and enforce server policy", "P0 SQL connections/catalog discovery"),
"semantic-modeling-studio": ("Semantic Modeling", "Source explorer, entity graph, relationship/cardinality editor, glossary, source mappings, formula/metric authoring, validation/test panel and revision comparison", "AI suggestions remain drafts with no extra read/publish authority; import/export is P1; server checks ambiguity and grain", "P0 visual physical/logical/business modeling and metric definitions"),
"query-workbench": ("Analytical Query", "Monaco SQL editor, semantic query builder, dataset explorer, history/saved queries, preview, authorized plan view and query-to-tool action", "SQL availability reflects explicit permission; all previews/results run through governed API; do not auto-execute editor text", "P0 basic workbench"),
"pipeline-studio": ("Analytics Pipeline", "React Flow graph, typed node palette/config editors, edge diagnostics, parameters, run status and intermediate-result inspection", "Serialize product DAG independently of graph-library layout; invalid/cyclic graphs remain editable but cannot publish/run", "P0 eleven basic analytical node types"),
"tool-management-studio": ("AI Tool Management", "Source/revision picker, input/output schema preview, permissions/limits/exposure editor and logical endpoint binding", "Never generate arbitrary code/HTTP bodies; validate source closure and consumer restrictions before publish", "P0 no-code tool publishing and multiple logical endpoints"),
"assistant-studio": ("AI Assistant", "Assistant name/instructions/provider/model, allowed tools/models, context, retention/memory, formatting and sharing controls", "No provider credentials in browser; configuration cannot elevate caller; outbound metadata/data consent is independently governed", "P0 basic configuration; advanced memory P2"),
"analytics-workspace": ("Result Management", "Conversation alongside result tables, charts, metric cards, saved analysis, history, sharing and governed export actions", "Present provenance and freshness/completeness warnings consistently; export needs separate grant; non-AI exploration remains accessible", "P0 tables/charts/saved analyses; dashboard builder P1"),
"monitoring-studio": ("Intelligence Monitoring", "Metric/dataset target selection, thresholds, trend/anomaly configuration, schedules and event history", "No operational action nodes; recipient/delivery policy is distinct from monitor editing", "P1 scheduled execution; P2 continuous monitoring UI"),
"governance-center": ("Data Governance", "Role/group grants, typed policy designer, simulation, classification, masking, sharing and audit views", "Prevent self-escalation and show organization constraints as non-relaxable; simulation explanations must redact hidden data", "P0 basic role/policy management and audit; advanced designer features later"),
"deployment-center": ("Deployment Management", "Inventory, health, approved configuration, versions, upgrade/recovery status and future plane registration", "Operator visibility does not grant data-read rights; never show secrets or expose arbitrary shell actions", "P0 essential status/runbook entry; distributed management P2"),
}
    for slug, (owner, surfaces, safety, priority) in studios.items():
        put("09-frontend", slug, f"## Feature ownership\n\nOwner: {owner}. {priority}. No UI is implemented.\n\n## Required surfaces\n\n{surfaces}. Keep route/controller, API adapter, form/DSL mapping and presentational components separate.\n\n## Security and validation\n\n{safety}. Render server diagnostics by field/node without exposing driver internals. Handle conflict without overwriting user drafts.\n\n## Acceptance\n\nAn authorized synthetic fixture can complete the authoring/exploration journey without source changes. A denied/foreign resource is unavailable, tenant switches clear sensitive state, keyboard navigation works, and stale/partial output is visibly labelled. Test server enforcement independently of UI restrictions. See [frontend architecture](frontend-architecture.md) and [MVP scenario](../12-mvp/mvp-acceptance-criteria.md).")


TECH = [
("Python / FastAPI / Pydantic", "Typed API hosts and validation adapters", "Check Python runtime support, async cancellation, schema generation and validation semantics", "Django, Starlette"),
("SQLAlchemy / Alembic", "Context-owned PostgreSQL persistence and migrations", "Check async drivers, RLS pool reset, migration downgrade/restore and transaction boundaries", "psycopg with explicit SQL"),
("TypeScript / React / Vite", "Typed browser application and build", "Pin Node/TS/React support matrix and test offline build, CSP and chunk loading", "Alternative maintained UI/build systems"),
("Tailwind / shadcn/ui", "Accessible UI tokens/components", "Review copied/generated component licenses, accessibility and build reproducibility", "Custom accessible component set"),
("React Flow / Monaco / ECharts", "Graph studios, SQL editor and visualization", "Check rendering scale, keyboard access, workers/CSP, export policy and optional commercial features", "Alternative graph/editor/chart libraries"),
("DuckDB", "Embedded analytical adapter", "Restrict extensions/file/network access, verify concurrency/memory/cancellation and offline packaging", "Native SQL, Polars"),
("Polars / Arrow / Ibis", "Columnar processing/interchange and optional translation adapter", "Test type/null/time/decimal compatibility, copy behavior and expression translation without leaking types into domain", "Direct native adapters"),
("SQLGlot", "Dialect-aware AST parse/rewrite candidate", "Adversarial PostgreSQL/T-SQL/Oracle AST, function and policy-rewrite coverage; parsing alone is not SQL safety", "Dialect-specific parsers"),
("NumPy / SciPy / scikit-learn / statsmodels", "Approved statistical/ML algorithm adapters", "Review compiled wheels, reproducibility, numerical types, model provenance and resource limits", "Source-native analytics or approved plugins"),
("PostgreSQL", "Authoritative operational state per deployment", "Validate supported server/driver versions, RLS, backup/WAL recovery and isolated context migrations", "Other relational stores only via new ADR"),
("RabbitMQ / Celery", "Broker and background analytical job adapters", "Check redelivery, leases, cancellation, serializers, scoped routing and air-gap artifact chain", "Alternative broker/worker ports"),
("Valkey", "Optional cache adapter", "Test ACLs, TLS, tenant/policy keying, invalidation and no sensitive shared-cache leakage", "No cache or PostgreSQL-backed cache"),
("S3-compatible storage", "Artifacts, snapshots and managed datasets", "Select actual implementation; test IAM, encryption, lifecycle, versioning and restore semantics", "Approved filesystem object-store adapter"),
("OAuth 2.0 / OIDC / candidate OPA", "Identity standards and optional policy backend", "Verify flows/provider claims and decision/obligation combining; OPA is not selected by this document", "Product-owned basic evaluator behind port"),
("Official MCP Python SDK", "MCP protocol adapter", "Select/pin SDK and protocol revision together; test initialization, discovery, auth, sessions, tools and result mapping", "Other compliant adapters only after review"),
("Pytest / Ruff / Mypy / Vitest / Playwright", "Future unit/static/UI/e2e tooling", "Check supported runtimes, offline browser binaries, plugin licenses and deterministic CI", "Equivalent approved tools"),
("Docker / Compose", "On-premise packaging candidates", "Review runtime/desktop distribution terms, rootless isolation, image provenance and offline installation", "Approved OCI runtime; Kubernetes later"),
("OpenTelemetry / Prometheus / Grafana", "Sanitized traces/metrics/operator views", "Review agent/plugin/distribution licensing, cardinality, auth, egress and offline dashboards", "Approved internal observability stack"),
]


def infrastructure() -> None:
    put("10-infrastructure", "technology-stack", "## Baseline, not installed software\n\nBackend Python/FastAPI/Pydantic/SQLAlchemy/Alembic; frontend TypeScript/React/Vite plus provisional UI libraries; PostgreSQL operational authority; analytical and persistent adapters remain subject to evaluation. Only a Python standard-library foundation validator and optional development JSON Schema validation are currently executable.\n\nSee [technology evaluation](technology-evaluation.md). No supported product version matrix, dependency lock, benchmark or external compatibility certification exists yet. Do not install every candidate: native SQL P0 needs are evaluated first; advanced analytical libraries follow their priority.")
    table = "| Candidate | Purpose and fit | Required compatibility/security PoC | Alternatives |\n|---|---|---|---|\n" + "\n".join(f"| {a} | {b} | {c} | {d} |" for a,b,c,d in TECH)
    put("10-infrastructure", "technology-evaluation", """## Evaluation policy

All library-level selections are provisional. Supported versions are **TBD pending evidence**, not latest-version assumptions. Architecture accepts Python/TypeScript and PostgreSQL operational authority, not a fully validated distribution. For every candidate below create an evaluation record with exact version, upstream license text/source, transitive licenses, notices, SBOM, maintenance/advisory history and commercial distribution assessment by an authorized reviewer. No licensing conclusion is asserted here.

## Common adoption gates

1. Reproduce pinned dependency resolution on approved OS/architecture; record runtime, compiler, driver and binary compatibility.
2. Review commercial/on-premise redistribution, optional commercial features, trademarks and copyleft/notice obligations with counsel where needed.
3. Build an offline signed/hashed wheel/npm/container/browser artifact bundle; demonstrate no install/runtime download in air-gap mode.
4. Threat-test network/file/process access, update provenance and secrets; define vulnerability patch/replacement ownership.
5. Test maintenance risk: release cadence, supported versions, critical maintainers, end-of-life and migration path.
6. Publish sanitized PoC artifacts and approval before adding a production dependency; no invented pass results.

""" + table + "\n\n## Status\n\nNo candidate PoC or legal review has been executed. Track outcomes in [open issues](../13-development/open-issues-and-validation.md). Optional jsonschema use validates the foundation only; it is not evidence that the product stack is compatible.")
    narrative("10-infrastructure", {
"database-strategy": """## Authority and ownership

Use one dedicated PostgreSQL instance per initial enterprise deployment. Context-owned schemas/tables and repository interfaces prevent unrestricted shared-domain access. Organization/workspace keys and database-level isolation complement app checks. Separate runtime/application/migration/audit roles; no superuser or RLS-bypass role for requests.

Migrations are context-owned, ordered, transactional where supported and tested with pooled tenant-context reset. Back up metadata and revision dependencies consistently. Physical partitioning, connection sizing and dedicated tenant databases are future validated choices, not assumed P0 designs.""",
"message-broker": """## Queue contract

RabbitMQ with Celery is a provisional delivery/worker combination. Domain uses job/event ports, not task decorators. Messages carry scoped IDs, revision refs, deadlines, request digests and correlation, never raw credentials or unapproved samples.

Assume at-least-once delivery. Deduplicate acceptance, lease attempts, reject expired/cross-scope messages and bound retry/dead-letter retention. Per-tenant quotas and broker ACLs complement message validation. Test redelivery, worker death, poison messages, ordering assumptions and cancellation; no exactly-once claim.""",
"cache-strategy": """## Cache safety

Valkey is a candidate, not required for correct operation. Cache descriptors, plans/results only when permitted. Keys include tenant/workspace, normalized parameters, full revision closure, freshness and effective policy fingerprint. Values carry classification, TTL and source timestamps; ACL/namespace alone is not sufficient.

Reauthorize cache reads and invalidate on policy/resource revocation. Never share sensitive assistant/conversation state across identities. Cache failure may fall back to authorized fresh execution, never broader data access or falsely current stale output.""",
"object-storage": """## Analytical artifacts

Use an S3-compatible port for result artifacts, snapshots and permitted materializations. Actual storage implementation remains unresolved. Scope bucket/prefix, encryption context, lifecycle and access grants; opaque IDs resolve through Result Management. Public buckets and stable ungoverned download URLs are forbidden.

Authorize every artifact/page/export access and enforce retention/deletion. Temporary paths must not survive cancellation indefinitely. Verify versioning, multipart cleanup, digest integrity and restore behavior with the selected implementation before compatibility claims.""",
"job-execution": """## Worker topology

Separate query, analytics, extension, background job and scheduler processes. Background jobs may use control-plane application entrypoints without sharing request workers. Scheduler is P1. Queue adapters submit immutable scoped jobs to Execution Management; direct Celery task invocation cannot bypass policy.

Use admission quotas, attempt leases, deadlines, cooperative/forced cancellation and cleanup. Revalidate at dispatch and delivery. A crashed worker's attempt becomes failed/expired before another accepted attempt can complete logically. See [execution job](../06-contracts/execution-job.md).""",
"deployment-strategy": """## Packaging stages

P0 targets standalone dedicated on-premise deployment with one data plane. Compose/OCI packaging is proposed after dependency and isolation PoCs; no runnable Compose deployment exists now. Cloud/SaaS/hybrid and Kubernetes need separate operational validation.

Pin image digests, dependencies, migrations, secrets bindings and configuration schemas. Preflight checks detect unsupported versions, missing credentials, insufficient quotas, network/locality conflicts and incomplete backup policy. Upgrades must support recoverable rollback without rewriting immutable revisions.""",
"on-premise-deployment": """## Required operator runbook

Inventory approved hosts, OS/runtime, storage, identity, network routes, certificates and secret backend. Obtain artifacts with integrity/SBOM evidence, validate configuration, initialize dedicated state, bootstrap an authorized administrator through a protected one-time procedure and remove bootstrap authority.

Verify health, isolation, source read-only behavior, LLM-disabled analytics and audit before admitting users. Document upgrade, certificate/key rotation, backup, restore, incident response and artifact cleanup. Hardware sizing and installation support matrix await capacity validation; no minimum requirements are invented.""",
"air-gapped-deployment": """## Offline artifact chain

Produce an approved inventory of wheels, npm packages, images, database drivers/client libraries, browser binaries, notices, SBOMs and signatures/digests. Use a staged internal registry/media transfer with provenance and malware checks; build/install against offline mirrors. Optional LLMs must be local/approved or disabled.

Disable required telemetry, update, licensing and model-download calls. Test DNS/network-denied installation, startup, upgrades, analytics, backup/restore and dependency scanning updates. Rehearsal and licensing review are required before claiming air-gap support; no such validation has happened yet.""",
"backup-and-recovery": """## Recovery scope

Back up authoritative PostgreSQL state/revisions, artifact manifests and stored analytical data where retained, secret-provider recovery material, encryption keys, identity/deployment configuration and audit evidence under separate controls. Cache can be regenerated; losing a cache must not lose authoritative definitions.

Approve RPO/RTO, retention and jurisdiction with operators. Perform isolated restore, verify referential/revision integrity, secret re-binding and audit continuity, then rerun tenant-denial and P0 analytical scenarios. Database backup alone cannot restore encrypted artifacts without keys. No recovery objective is claimed until tested.""",
"observability": """## Signals and access

OpenTelemetry traces and Prometheus/Grafana are candidates for execution duration, queue depth, denial/failure/cancellation counts, quota saturation and runtime health. Trace IDs correlate audit without copying rows, prompts, SQL parameters or secrets. Avoid tenant/user/source names as public metric labels.

Telemetry obeys classification/locality, retention and read authorization. Separate audit durability from best-effort debug signals. Detect policy/audit outage, worker lease loss, cleanup backlog and artifact storage failures. SLO alert thresholds depend on approved workload targets, not guessed constants.""",
"capacity-planning": """## Required workload model

Collect permitted source count/types, table sizes, query shapes/selectivity, concurrent identities, pipeline width, row/byte output, retention/materialization, LLM call limits and backup windows. Classify live-source versus managed-storage work and identify locality restrictions.

Benchmark native pushdown, cancellation, large joins, queue saturation and isolated concurrent tenants on a named reference environment. Record p50/p95/p99 latency, throughput, memory/CPU/disk/network and source load without publishing universal targets. Operator-approved production SLOs and RPO/RTO are blocking open issues before release.""",
})


def testing() -> None:
    layers = {
"testing-strategy": "Use a layered pyramid: pure domain unit tests; owning adapter integration tests; versioned schema/protocol contract tests; adversarial security tests; load/cancellation tests; end-to-end user scenarios. Every behavior test names requirement/acceptance IDs. Only the foundation validator exists now; this strategy is not test execution evidence.",
"unit-testing": "Test aggregate invariants without network/framework/ORM/engine dependencies: membership scope, semantic grain/cardinality, metric type/aggregation, DAG cycles/ports, deny precedence, revision immutability and job state transitions. Use deterministic clocks/IDs and explicit fake ports, not mocks of unowned internals.",
"integration-testing": "Use disposable approved PostgreSQL/SQL Server/Oracle fixtures with read-only source identities and separate management roles. Test RLS pool reuse, migrations, driver cancellation, outbox atomicity, broker redelivery, storage cleanup and secret broker grants. Exact driver/server version matrices require PoCs; never run against customer production databases.",
"contract-testing": "Run `python scripts/validate_foundation.py --require-jsonschema` after installing the approved validation-only dependency. Check Draft 2020-12 schemas, synthetic fixtures, local references and negative mutations. Later test generated OpenAPI/DTO parity, adapter capability/error contracts, selected MCP SDK negotiation and result/schema invariants. Structural validation is not authorization or protocol certification.",
"security-testing": "Exercise every threat-model row through REST, MCP, assistant, BI candidate adapters and direct runtime boundaries. Include tenant/workspace isolation, SQL function side effects, permission revocation, SSRF, unsafe plugins, secret canaries, cache inference and prompt injection. Denials must create no protected output/effects and sanitized audit evidence. Unsupported adapter capabilities remain disabled.",
"performance-testing": "Define representative source and workload fixtures before targets. Measure queue admission, native pushdown, intermediate joins, concurrent tenants, cancellation, timeout, memory pressure and cleanup. Assert quotas are enforced, not an invented throughput threshold. Compare quality/freshness labels under degraded sources and ensure load never disables policy or audit.",
"end-to-end-testing": "Automate the Balanced MVP journey through actual UI and public APIs once implemented. Use a synthetic read-only source, two organizations/workspaces and multiple roles. Run with a deterministic test LLM adapter for policy/evidence assertions plus a separately validated real provider adapter; repeat core journey with LLM and Oracle AI absent. Never modify application source to complete the user journey.",
"acceptance-testing": "Release owners execute each P0 acceptance assertion, associated denial cases, restore rehearsal and on-premise install. Store sanitized fixture/version/command/result evidence. P1/P2 scenarios are separately tracked and cannot silently block or inflate P0. Review unresolved security/compatibility issues and never mark behavioral acceptance passed because schema fixtures validated.",
}
    for slug, text in layers.items():
        put("11-testing", slug, f"## Objective and test design\n\n{text}\n\n## Fixtures and ownership\n\nThe owning context maintains synthetic positive/negative fixtures and explicit expected outcomes. No real credentials or raw enterprise records are allowed. Use unique IDs and reset test environments safely; tests must not commit/push or provision unapproved resources.\n\n## Evidence and gate\n\nRecord environment/dependency versions, executed command, test names, expected/actual result and known skips. Link [requirements traceability](../02-requirements/requirements-traceability.md), [MVP acceptance](../12-mvp/mvp-acceptance-criteria.md) and [open validation issues](../13-development/open-issues-and-validation.md). Behavioral tests are pending product implementation.")


P0 = [
("Organization/workspace and memberships", "IDENT ORG WORK"),
("Central authorization, isolation, secrets and audit", "POLICY AUDIT"),
("SQL connection framework and three initial database connectors", "CONN DISC CAT"),
("Visual semantic models and business metrics", "SEM METRIC"),
("Semantic query, governed direct SQL and Query Workbench", "QUERY QWB EXEC"),
("Visual basic pipelines and isolated execution", "PIPELINE PSTUDIO ANALYTICS"),
("Dynamic tools, no-code publication and logical MCP endpoints", "TOOL REG MCP"),
("Basic assistant, provider port and governed conversations", "ASSIST LLM"),
("REST, structured results, tables/charts and provenance", "RESULT TRUST UX"),
("Revisions and independent on-premise deployment", "CONFIG DEPLOY"),
]

STEPS = [
("Create an organization", "Platform-authorized creator receives an organization ID; unauthorized public enrollment fails", "ORG"),
("Create a workspace", "Workspace belongs to that organization and cannot bind a foreign organization", "WORK"),
("Configure users and permissions", "Administrator assigns least-privilege groups with independent read/SQL/publish/AI grants", "IDENT POLICY"),
("Connect to an enterprise database", "Connection uses secret reference, TLS and independently verified read-only source account", "CONN"),
("Discover permitted metadata", "Only authorized schemas/tables/columns appear; sampling is not implicit", "DISC CAT"),
("Create a semantic model visually", "Physical/logical/business mappings validate grain, columns and relationships", "SEM"),
("Define business metrics", "Published metric references a validated semantic revision and expected synthetic aggregate", "METRIC"),
("Execute semantic queries", "Permitted dimensions/metrics return expected fixture values with row/column controls", "QUERY"),
("Execute authorized read-only SQL", "Dialect-safe bound request succeeds; unsafe statements/functions are rejected", "QUERY QWB"),
("Design a basic pipeline visually", "Input/transform/aggregate/output DAG validates ports and cycles server-side", "PIPELINE PSTUDIO"),
("Execute the pipeline", "Isolated worker records the exact pipeline revision and bounded execution state", "EXEC PIPELINE"),
("Inspect structured results", "Result rows match output schema and quality/freshness labels", "RESULT TRUST"),
("Generate an analytical MCP tool", "No-code authoring pins a source revision, schemas, limits and exposure policy", "TOOL REG"),
("Publish a logical MCP endpoint", "Endpoint binds allowed tools/consumers without a dedicated physical server", "MCP"),
("Connect an external MCP client", "Selected SDK/spec negotiation and authenticated endpoint access pass actual contract tests", "MCP"),
("Execute the analytical tool", "Invocation reauthorizes source/tool/output and returns equivalent governed result", "MCP TOOL"),
("Configure a basic assistant", "Choose approved provider/model, tool restrictions, retention and sharing without credentials in UI", "ASSIST LLM"),
("Ask an analytical question", "Assistant proposes only permitted tools within original caller authority", "ASSIST"),
("Receive governed results", "Calculations come from Analytics Core and response cites accessible execution/result evidence", "ASSIST RESULT"),
("Display tables and charts", "Both views show consistent masked data and quality/freshness warnings", "UX"),
("Inspect authorized provenance", "Accessible source/revision/timestamp metadata is visible; restricted lineage is redacted", "TRUST"),
("Verify audit history", "Authorized auditor correlates identity, decision, resource revision, execution and outcome without raw secrets", "AUDIT"),
]

NEGATIVE = [
("Unauthorized data", "Remove source read permission while keeping tool/resource visible; request denies with no rows"),
("Cross-tenant access", "Replay organization/workspace IDs, result cursors, queue messages and artifact references from a foreign scope; no disclosure/effect"),
("Unauthorized SQL", "A user without sql.execute and an external AI identity with default settings both fail SQL submission"),
("Operational writes", "Attempt DML/DDL, procedures, side-effecting SELECT, COPY/file/network functions and multi-statements on each initial dialect; all denied before effects"),
("Unauthorized AI exposure", "Allow reading but remove metadata/sample/result LLM exposure; no provider request carries protected content"),
("Unauthorized BI exports", "Read-authorized user requests an extract/download without export grant; deny or unavailable capability, with no transfer. P1 adapter tests extend this same gate"),
("Hidden MCP tools", "A client lacking discovery permission never receives tool identifier, description or schema in listings/errors"),
("Unauthorized tool execution", "Invoke a hidden/revoked/policy-changed tool by known ID; execution denies despite an older cached descriptor"),
("Secret-free exports", "Validate synthetic export fixtures and secret-canary sanitizer now; actual export endpoints remain P1 and disabled until tested. No package/log/job may contain credential values"),
("No LLM", "Disable provider configuration/egress; users still connect/model/query/pipeline/publish tools and inspect results; assistant shows unavailable without blocking analytics"),
("No Oracle AI", "Remove Oracle AI connectivity/configuration; the full generic REST/MCP and non-Oracle user journey still works"),
]


def mvp() -> None:
    scope = "## P0 release boundary\n\n" + "\n".join(f"- {name}: requirements {codes}." for name,codes in P0)
    scope += "\n\nAuthentication, application/database isolation, secret management, mandatory policy checks, resource ownership, immutable executable revisions, audit and quotas are non-optional. Initial connectors are PostgreSQL, Microsoft SQL Server and Oracle Database, subject to per-dialect PoCs; priorities are preliminary, but removing a planned P0 connector requires explicit scope review.\n\n## P1 enhancements\n\nBasic BI connectors, dashboard builder, scheduled execution, basic statistics/forecasting, configuration import/export, lineage visualization, intelligent semantic suggestions, MySQL/MariaDB/CSV/Excel/Parquet and basic materialization. None becomes an implicit P0 requirement.\n\n## P2 target\n\nAdvanced ML/statistics, continuous anomaly monitoring, private marketplace, industry packs, distributed planes/processing, advanced BI/assistants/governance. [ADR-059](../adr/ADR-059-balanced-mvp-strategy.md) establishes the Balanced MVP direction."
    put("12-mvp", "mvp-scope", scope)
    put("12-mvp", "feature-priorities", "## Authoritative prioritization\n\nUse [scope](mvp-scope.md). P0 means a basic complete governed experience, not every target feature in a subsystem. PostgreSQL/SQL Server/Oracle are initial P0 source priorities; MySQL/MariaDB/files P1; MongoDB/REST data APIs/ClickHouse P2. Connector ordering is preliminary, not a core architecture restriction.\n\nConfiguration schemas and revision foundations are P0 engineering contracts; running import/export is P1. Pipeline Chart/basic result visualization is P0; dashboard builder is P1. Optional assistant/provider integration is P0 capability but never a mandatory runtime dependency. Scheduler directory is architecture scaffolding only until P1.")
    put("12-mvp", "mvp-architecture", "## Minimal complete topology\n\nOne modular control-plane deployment, protocol adapter hosts, one data plane with isolated query/analytics/background workers and restricted extension boundary. Dedicated PostgreSQL operational authority; other adapters selected only after necessary PoCs. Scheduler, BI extractors and distributed planes are not P0 runtime prerequisites.\n\nUse native pushdown first, product-owned semantic/logical representations, basic typed DAG nodes and a common result envelope. Runtime/output enforcement and source read-only credentials are required even in local evaluation. See [architecture overview](../03-architecture/architecture-overview.md).")
    put("12-mvp", "mvp-use-cases", "## Release journeys\n\nAdministrator bootstraps identity/membership and policies; engineer configures and discovers a read-only SQL source; analyst visually defines semantic model/metric, queries and builds a DAG; publisher creates a tool/endpoint; external client invokes with independent identity; business user obtains evidence-based assistant results and inspects tables/charts/provenance; auditor verifies decisions.\n\nThe [ordered 22-step scenario](mvp-acceptance-criteria.md) is normative acceptance coverage. A successful privileged demo is insufficient: use distinct least-privilege personas and a second tenant, repeat denied operations and disconnect LLM/Oracle AI independently.")
    lines = ["## Fixture and execution rules", "", "Prepare two synthetic organizations/workspaces, administrator/engineer/analyst/user/service/auditor identities and a known regional-sales dataset in an approved read-only source fixture. Execute the full journey without modifying product source code. Repeat connector-specific query/security assertions for all initial database adapters. Record actual UI/API/protocol evidence; all behavioral tests are currently pending implementation.", "", "| Step / acceptance ID | Action | Observable assertion | Requirements |", "|---|---|---|---|"]
    for n,(action, assertion,codes) in enumerate(STEPS,1):
        lines.append(f"| **AC-MVP-{n:03d}** | {action} | {assertion} | {'; '.join('FR-'+c+'-001..003' for c in codes.split())} |")
    lines += ["", "## Negative release scenarios", "", "| Acceptance ID | Threat / independence | Expected assertion |", "|---|---|---|"]
    for n,(name, expectation) in enumerate(NEGATIVE,1):
        lines.append(f"| **AC-NEG-{n:03d}** | {name} | {expectation} |")
    lines += ["", "## Security and priority interpretation", "", "Every denial is sanitized and auditable and creates no protected output/effect. Export exclusion is a P0 contract/sanitizer invariant, not a requirement to implement P1 configuration export or BI adapters. Unsupported routes remain unavailable/default-deny. P1 adds real export/BI positive integration tests before enabling those capabilities.", "", "Test policy loss, membership revocation between submission/dispatch/delivery, stale/partial labels, quotas/cancellation and restore validation as additional non-functional gates. See [traceability](../02-requirements/requirements-traceability.md)."]
    put("12-mvp", "mvp-acceptance-criteria", "\n".join(lines))
    put("12-mvp", "mvp-exclusions", "## Explicit exclusions\n\nNo general-purpose automation, external operational writes, arbitrary shell/HTTP tools, RPA, operational emails/SMS, general agents, full BI report replacement or pixel-perfect output. These are product boundaries, not merely deferred features.\n\nP1/P2 deferred features are listed in [scope](mvp-scope.md): BI/dashboard/scheduling/import-export/statistics/materialization enhancements, then advanced/distributed/marketplace capabilities. P0 includes future-safe ports, not empty runnable services or preinstalled dependencies for them. No universal approval workflow, mandatory certification or required replication.")
    put("12-mvp", "mvp-release-checklist", """## Release gates (all pending implementation)

- [ ] Foundation architecture, contracts and proposed refinements reviewed.
- [ ] Each P0 acceptance step and denial scenario has executed evidence.
- [ ] Initial connector/dialect and selected MCP SDK/spec compatibility verified.
- [ ] Dependency versions, licenses, SBOM, provenance and offline artifacts approved.
- [ ] Tenant/RLS/pool/cache/queue/object/conversation isolation and secret controls verified.
- [ ] Policy outage, revocation, cancellation, quotas and audit integrity tested.
- [ ] On-premise installation, upgrade and key-aware backup/restore rehearsed.
- [ ] Operator-approved workload targets, production SLOs and RPO/RTO documented.
- [ ] Private vulnerability reporting process/contact and support responsibilities approved.
- [ ] No mandatory LLM/Oracle AI dependency; no unimplemented feature or compatibility claim in release notes.
- [ ] P1/P2 features are disabled unless separately accepted; open issues have explicit release disposition.

See [acceptance criteria](mvp-acceptance-criteria.md) and [validation register](../13-development/open-issues-and-validation.md).""")


ISSUES = [
("VAL-001", "Technology licensing review", "Authorized legal/engineering reviewer", "Exact artifacts, upstream license texts, transitive notices and commercial redistribution assessment", "Before adding/releasing dependencies"),
("VAL-002", "Dependency version compatibility", "Build/architecture owner", "Pinned Python/Node/driver/UI/analytics matrix and clean reproducible build", "Before production dependency selection"),
("VAL-003", "MCP protocol compatibility", "Integration owner", "Selected spec/official SDK versions, auth/session/negotiation/tool-result tests", "Before MCP implementation claims"),
("VAL-004", "SQL dialect support", "Query/connector owner", "Per-dialect AST, rewrite, safe-function, read-only and cancellation tests", "Before enabling each SQL adapter"),
("VAL-005", "Cross-source query limitations", "Query/semantic owner", "Supported operator/type/join matrix, transfer permission/locality and deny behavior", "Before federation capability enabled"),
("VAL-006", "Policy enforcement design", "Security/Governance owner", "Combining/obligation contract, revocation races, row/column enforcement and candidate evaluator review", "Before protected execution"),
("VAL-007", "Plugin sandbox implementation", "Runtime/security owner", "Threat-driven process/container/WASM evaluation with breakout/resource tests", "Before executable untrusted extensions"),
("VAL-008", "BI protocol compatibility", "BI owner", "Named consumer/version/mode/protocol test including identity and downstream caching", "Before P1 BI support claims"),
("VAL-009", "Data plane communication security", "Security/deployment owner", "Workload identity, mTLS/capability replay/audience, expiry and locality design tests", "Before control/data-plane dispatch"),
("VAL-010", "Performance and capacity targets", "Runtime/operator owner", "Representative workload, reference hardware and measured admission/latency/resource behavior", "Before sizing guidance/release"),
("VAL-011", "Production SLOs", "Product/operator owner", "Approved availability/latency/durability targets, error budgets and alert ownership", "Before production release"),
("VAL-012", "Air-gapped dependency distribution", "Build/deployment owner", "Signed offline artifact bundle, notices, installation/upgrade with blocked egress", "Before claiming air-gap readiness"),
("VAL-013", "Secret storage implementation", "Security/operator owner", "Selected backend, bootstrap/rotation/revocation/recovery and brokered capability PoCs", "Before real credentials"),
("VAL-014", "Backup and recovery objectives", "Database/operator owner", "Approved RPO/RTO, key/material recovery and isolated restore rehearsal", "Before production release"),
("VAL-015", "Resource publication/revision/package refinements", "Domain architecture owner", "Review ADR-036/037/038/041/045, snapshot triggers and import transaction compensation", "Before persistence mechanics"),
("VAL-016", "Local identity and administrator bootstrap", "Identity/security owner", "Session/password/token design, recovery, rate/replay protection and offline login tests", "Before platform foundation enabled"),
("VAL-017", "Audit outage and retention", "Security/operator owner", "Mandatory audit-intent behavior, bounded spool decision, integrity/retention/access tests", "Before protected effects"),
("VAL-018", "Commercial licensing domain", "Product/legal owner", "Decide whether entitlement checks exist and preserve offline independence", "Before any enforcement added"),
("VAL-019", "Resource kinds without detailed schemas", "Owning context authors", "Dataset/BIPublication/Monitor/Dashboard kind schemas and valid/invalid fixtures", "Before kind-specific import/API enabled"),
]


def development() -> None:
    narrative("13-development", {
"repository-structure": """## Root structure

apps contains composition hosts and web console; packages contains domain/application/engine/SDK contracts; extensions contains approved category artifacts; schemas/examples contain draft contracts and synthetic fixtures. infrastructure/deployments hold packaging design; tests holds intended test layers; scripts/tooling holds foundation tools; docs is the authoritative engineering specification.

The requested monorepo is created directly at the existing repository root, not in a second nested repository. Empty implementation directories use responsibility READMEs. Existing resources/images remain untouched and ignored pending publication review. See [root README](../../README.md).""",
"development-standards": """## Change unit

Identify context, requirement IDs, contracts and acceptance tests before implementation. Keep changes phase-scoped and reviewable. Use English technical identifiers and explicit error/result types. Validate input, scope and output; handle cancellation and idempotency at effect boundaries.

No dependency is approved merely by appearing in the stack baseline. Pin reviewed versions and provenance after PoCs. Run applicable tests and foundation validation, report actual commands/results/skips, and update docs/ADRs/traceability together. No agent may commit or push; users run their own PowerShell Git commands if needed.""",
"python-standards": """## Package and type boundaries

Use valid `eaag_<name>` package names under src layout when implementation begins; hyphenated repository directories are not import names. Domain uses explicit typed value objects and no ORM/FastAPI/engine/provider imports. Application ports describe side effects; adapters map Pydantic/SQLAlchemy/driver types at boundaries.

Use typed parameters/returns, explicit UTC/time/decimal semantics, immutable revision inputs and sanitized exceptions. Prefer dependency injection over global clients. Test cancellation, pooled session reset and transaction rollback. Ruff/Mypy/Pytest configuration and supported runtime matrix require initial tooling review rather than invented clean checks.""",
"typescript-standards": """## UI implementation constraints

Use strict TypeScript with explicit API DTOs, discriminated request/result states and no `any` at security boundaries. Feature folders align with contexts. Canonical semantic/pipeline DSL differs from editor/React Flow state; validate server round trips.

Do not store secrets or sensitive result/conversation caches in persistent browser storage by default. Cancel/clear state on scope change, handle optimistic conflicts and render untrusted content safely. Vitest/Playwright tests cover keyboard access, server denials and stale/partial labels. Runtime/tool versions remain provisional.""",
"dependency-rules": """## Allowed dependency graph

Host/transport/infrastructure adapter → application facade/ports → domain. Pure domain depends only on standard types and explicitly owned value contracts. Contracts contain data definitions, not domain behavior. Engine-specific translation lives in adapters; logical analytical representation is product-owned. SDKs expose limited contracts, not application internals.

## Forbidden edges

Domain → FastAPI/SQLAlchemy/Celery/MCP/LLM/DuckDB/Polars/Ibis; package → application host; UI → database/secrets/broker; one context → another context's repository/tables; plugin → raw source credentials or unrestricted host APIs. Resolve legitimate cross-context needs through owning facades and immutable IDs/revisions.

## Enforcement plan

Add import-boundary/static tests with the first source packages, integration tests for repository scope and architectural review for new edges. No source modules currently exist, so no import-boundary test pass is claimed. Shared deployment does not authorize shared model access.""",
"coding-agent-guidelines": """## Mandatory agent behavior

The root [AGENTS.md](../../AGENTS.md) is authoritative. Read architecture/specs/ADRs, identify ownership, implement only the requested phase and preserve user work. Never commit or push; provide PowerShell commands for the user if asked. Never bypass policy, add mandatory Oracle AI/LLM dependencies, couple domain to engines or load unrestricted plugins.

Report modified files, requirement IDs, actual executed tests and unresolved questions. Do not label drafts/fixtures as implemented features, installed infrastructure or verified compatibility. Raise conflicts through an ADR/open issue instead of silently changing scope.""",
"definition-of-ready": """## Entry criteria

A backlog item has an owning context, priority/phase, stable requirement and acceptance references, reviewed input/output/error contracts, dependency readiness, threat/tenant analysis, test fixtures and unresolved issue disposition. Dependency acquisition or infrastructure provisioning has explicit approval.

If the work depends on a proposed ADR refinement, specify whether review is needed before coding. Refuse ambiguous source-write, export, AI exposure or plugin capability requests until authority and boundary are clear. A plan alone is not implementation readiness.""",
"definition-of-done": """## Completion criteria

Implemented behavior matches reviewed contracts/invariants; positive, denial, cross-tenant, error and cancellation cases execute successfully where applicable. Owning context/dependency rules hold; documentation/ADRs/traceability and migration/recovery notes are updated. Dependencies have required provenance/license/security evidence.

Report exact test commands/results and skips; no unexecuted pass claims. No secret/enterprise data enters artifacts. P0 acceptance and release gates are satisfied only through actual product evidence, not foundation schema validation. The user controls all commit/push operations.""",
"documentation-maintenance": """## Sources of authority

Product boundaries and explicit accepted ADRs constrain specs. The MVP scope controls release priority. Subsystem files define stable requirement IDs; requirement registries reference rather than redefine them. Schemas govern draft structural shape; application specs govern semantic/security validation. The open register records unresolved decisions.

When changing contracts update examples, API drafts, related specs, traceability and negative tests in one review. Keep relative links valid and ADR IDs stable. Never regenerate over hand-edited files with the one-shot initializer. Run the maintained foundation validator; inspect Mermaid and prose manually because structural checks cannot prove architectural consistency.""",
})
    put("13-development", "open-issues-and-validation", "## Central technical validation register\n\nAll items are **Open / unvalidated**. Owners are accountable roles, not invented assigned people. Evidence and resolution must be recorded before the corresponding gate; no dates/estimates/results are fabricated.\n\n| ID | Question | Owner role | Required evidence/decision | Gate |\n|---|---|---|---|---|\n" + "\n".join(f"| {a} | {b} | {c} | {d} | {e} |" for a,b,c,d,e in ISSUES) + "\n\n## Scope conflicts resolved by this foundation\n\nP0 schema/revision foundation does not pull P1 configuration import/export into P0. P0 charts do not imply P1 dashboard building. P0 isolated execution does not imply a P1 runnable scheduler or P2 distributed planes. P0 security denies BI/export where adapters are absent; positive adapter/extraction tests remain P1. Mandatory uniform lifecycle/human approval are rejected. No pre-existing architecture conflict was found during inspection.")
    roadmap()


PHASES = [
("Engineering Foundation", "None; inspect and preserve existing files", "Repository, documentation, ADRs, contracts, tooling and PoC plans", "Review foundation; resolve blocking assumptions; validate links/schemas/fixtures", "Architecture and draft contract review complete; no production implementation", "Unreviewed refinements can become accidental design commitments"),
("Platform Foundation", "Phase 0 reviewed; VAL-006/013/016/017 disposition", "Organization/workspace/identity, authorization, policy ports, secrets, ownership, isolation and audit", "Implement scoped aggregates/repositories; bootstrap; service identities; policy evaluator; RLS; secret broker; audit outbox", "Authenticated fixture isolates two tenants; policy outages and secret canaries deny/leak nothing", "Identity bootstrap, self-escalation, RLS pooling and audit durability"),
("Data Connectivity", "Phase 1 identity/policy/secrets/audit; VAL-004", "Connector contracts, connection management, PostgreSQL and metadata catalog then initial SQL Server/Oracle adapters", "Implement read-only sessions, capability tests, explicit discovery and schema drift observations", "Each adapter passes allowed metadata/read and denied sampling/write/SSRF tests", "Driver licensing, dialect functions and unsafe connection options"),
("Semantic Intelligence", "Phase 2 catalogue references; reviewed DSL and revision mechanics", "Semantic domain/DSL, validation, metric engine and visual modeling UI", "Implement three model levels, join/grain checks, shared refs, formulas and typed UI mapping", "Visual model/metric predicts known synthetic aggregates and rejects invalid revisions/grain", "Ambiguous joins, aggregation correctness and reference drift"),
("Query and Execution", "Phase 3 semantic/metric types; VAL-004/005/006/009", "Query DSL/compiler, logical representation, governed SQL, routing, isolation, results and workbench", "Implement execution stages, native adapter, leases, limits/cancel, output masks, quality and result envelope", "Semantic/SQL results match fixtures, unsafe SQL denied, cross-tenant/cache/revocation tests pass", "Unenforceable SQL rewrites, resource exhaustion and stale results"),
("MCP and External Integration", "Phase 4 governed execution/results; VAL-003", "Tool DSL, registry, logical endpoints, tool authorization, REST and Oracle AI interoperability boundary", "Implement source-to-tool publication, filtered discovery, invocation and selected SDK adapter; no Oracle-specific core", "Generic external client invokes authorized tool; hidden/revoked tools stay unavailable; Oracle AI absent works", "Protocol negotiation, stale descriptor caches and privilege confusion"),
("Analytics Pipeline", "Phase 4 typed datasets/runtime; Phase 5 for pipeline-to-tool publication", "DAG/node contracts, basic nodes, validation, runtime and visual studio", "Implement cycles/ports/types, safe scheduling, eleven P0 nodes, cancellation and publication", "Visual DAG runs with exact revision; invalid cycles/types/actions and unauthorized intermediates denied", "Join fan-out, intermediate leakage and cascading cancellation"),
("Internal Analytics Assistant", "Phase 5 governed tools and Phase 6 pipeline tools; exposure/provider security review", "Provider ports, analytical context, conversations, governed calls, chat and evidence responses", "Implement scoped retention/context, one validated provider adapter, prompt defenses and evidence UI", "Assistant cannot exceed caller; calculations cite core results; provider-off analytics still works", "Prompt injection, provider egress and conversation isolation"),
("Analytical Experience", "Phase 4 results; Phases 6/7 experience integration", "P0 exploration/tables/charts/saved analyses; separate P1 dashboard/BI/scheduling enhancements", "Complete basic result UX; split P1 backlog for dashboard, tested BI adapter and optional schedules", "P0 table/chart/provenance journey complete without P1 enhancements", "Scope inflation and inconsistent output policies across views"),
("Enterprise Readiness", "All P0 paths integrated; licensing/compatibility/SLO/recovery issues resolved or gated", "Security/integration/load tests, on-premise install, recovery runbooks and acceptance evidence", "Rehearse install/upgrade/restore, verify offline targets, run denial/load tests and triage release blockers", "All P0 acceptance assertions and operator-approved non-functional gates have actual evidence", "Untested operations, missing keys and unsupported compatibility claims"),
]


def roadmap() -> None:
    parts = ["## Dependency-ordered phases", "", "No delivery dates, staffing, effort or budget is assumed. P0 must be reviewed before implementation; P1 additions remain independent optional backlog."]
    backlog = ["## Implementation backlog", "", "Status: not started except phase-0 artifact generation; foundation review remains pending.", "", "| Item | Phase/priority | Owning contexts | Deliverable and task slice | Prerequisite | Acceptance |", "|---|---|---|---|---|---|"]
    for n,(name, pre, deliver, tasks, ac, risk) in enumerate(PHASES):
        parts += [f"\n## Phase {n} — {name}", f"\n**Objective:** {deliver}.\n\n**Prerequisites / dependencies:** {pre}.\n\n**Deliverables:** {deliver}.\n\n**Implementation tasks:** {tasks}.\n\n**Acceptance criteria:** {ac}.\n\n**Technical risks:** {risk}."]
        backlog.append(f"| BL-{n:03d} | Phase {n} / {'P0 with explicitly separated P1 additions' if n == 8 else 'P0'} | Owners in [context inventory](../04-domain/bounded-contexts.md) | {tasks} | {pre} | {ac} |")
    backlog += ["", "## Follow-on items (not P0 gates)", "", "- BL-101 / P1: validated BI adapter, dashboard builder and scheduled execution; depend on result/output policy and execution identity.", "- BL-102 / P1: basic statistics/forecasting, configuration import/export, lineage visualization, intelligent suggestions, additional connectors and managed materialization; each needs reviewed schema/security fixtures.", "- BL-201 / P2: advanced ML/continuous monitoring, private marketplace, industry packs, distributed planes/engines and advanced BI/AI/governance; depend on approved extension/runtime boundaries.", "", "Before coding split each phase epic into context-owned vertical slices satisfying [definition of ready](definition-of-ready.md), with explicit FR-/AC- references from [traceability](../02-requirements/requirements-traceability.md). Do not implement an epic wholesale without the user's requested phase."]
    put("13-development", "development-roadmap", "\n".join(parts))
    put("13-development", "implementation-backlog", "\n".join(backlog))
    put("13-development", "implementation-dependencies", """## Critical dependency graph

```mermaid
flowchart LR
  F[Phase 0 foundation review] --> I[Phase 1 identity policy isolation]
  I --> C[Phase 2 connectivity catalog]
  C --> S[Phase 3 semantic metrics]
  S --> Q[Phase 4 query execution results]
  Q --> T[Phase 5 REST MCP tools]
  Q --> P[Phase 6 typed pipelines]
  T --> P
  T --> A[Phase 7 assistant]
  P --> A
  Q --> U[Phase 8 result experience]
  A --> U
  U --> R[Phase 9 enterprise verification]
  Q -. separate P1 work .-> B[BI dashboards schedules import export]
```

Early identity/policy/secret/audit and SQL/communication PoCs block protected execution. Result UI work can proceed after query contracts, but P0 release requires pipeline/tool/assistant integration. No P1 block is on the P0 critical path. For each phase see [roadmap](development-roadmap.md) and blocking [validation issues](open-issues-and-validation.md).""")


DIAGRAMS = {
"system-context": """flowchart LR
  H[Human users] -->|management and analytics| UI[Web console]
  UI --> G[Gateway platform]
  C[External MCP REST consumers including Oracle AI] -->|analytical requests| G
  ID[Enterprise identity] -->|verified claims| G
  G -->|authorized read-only queries| DB[Enterprise data sources]
  G -. governed context optional .-> L[Approved LLM]
  G -. governed datasets events optional .-> O[BI and analytical consumers]""",
"container-diagram": """flowchart TB
  UI[Web console] -->|management REST| CP[Control-plane modular monolith]
  UI -->|query request| CP
  MC[MCP clients] --> MG[MCP protocol adapter]
  MG -->|governed tool application port| CP
  CP -->|owned metadata| PG[Dedicated PostgreSQL]
  CP -->|scoped immutable job| Q[Query runtime process]
  CP -->|analytical job| A[Analytics worker process]
  CP -->|discovery and maintenance jobs| B[Background worker process]
  A -->|brokered approved capabilities| E[Isolated extension runtime]
  Q -->|read-only| D[Enterprise sources]
  B -->|permitted discovery| D
  Q --> R[Governed results and artifacts]
  A --> R
  R -->|output enforcement| CP
  S[Scheduler process P1] -. authorized submissions .-> CP""",
"component-diagram": """flowchart LR
  H[Transport handler] --> U[Application use case]
  U --> P[Policy decision port]
  U --> D[Owned domain aggregate]
  D --> V[Domain invariant services]
  U --> R[Owned repository port]
  AD[Persistence adapter] -->|implements| R
  U --> E[Execution port]
  U --> AU[Audit outbox port]
  E --> N[Normalize parse resolve]
  N --> L[Logical plan with obligations]
  L --> EN[Engine adapter]
  EN --> O[Validate and govern output]""",
"control-data-plane": """flowchart LR
  subgraph CP[Control plane management]
    DEF[Definitions ownership policy revisions]
    DIS[Scoped job dispatch]
    DEF --> DIS
  end
  subgraph DP[Data plane execution]
    AUTH[Reauthorize identity and obligations]
    RUN[Read-only analytical computation]
    OUT[Validate mask govern output]
    AUTH --> RUN --> OUT
  end
  DIS -->|authenticated job not raw secrets| AUTH
  OUT -->|governed result reference and status| DIS
  DP -->|permitted source reads| SRC[Enterprise source environment]""",
"domain-context-map": """flowchart LR
  I[Identity and Organization] --> G[Governance]
  C[Connectivity] --> CAT[Catalog]
  CAT --> S[Semantic]
  S --> M[Metrics]
  S --> Q[Query]
  M --> Q
  Q --> X[Execution]
  P[Pipeline] --> X
  G -->|decisions and obligations| X
  X --> R[Results]
  G -->|output constraints| R
  Q --> T[Tool management]
  P --> T
  T --> A[Assistant consumer]
  R --> B[BI consumer]
  CF[Configuration] -. commands via owners .-> S""",
"resource-relationships": """flowchart TD
  O[Organization] --> W[Workspace]
  O --> SH[Organization shared definition]
  W --> PR[Private definition]
  SH --> RV[Immutable revision]
  PR --> RV
  RV --> DEP[Pinned dependency references]
  RV --> PUB[Publication binding]
  PUB --> INV[Authorized invocation]
  INV --> EX[Execution with current policy]
  EX --> RES[Governed analytical result]""",
"analytical-query-sequence": """sequenceDiagram
  actor C as Caller
  participant API as Query API
  participant P as Policy
  participant Q as Query Runtime
  participant S as Read-only source
  participant R as Result Manager
  C->>API: Semantic or SQL request
  API->>P: Verified subject scope action
  P-->>API: Decision and obligations
  API->>Q: Pinned scoped job
  Q->>P: Reauthorize dispatch and source obligations
  Q->>Q: Parse resolve logical plan route
  Q->>S: Bound governed read
  S-->>Q: Typed data
  Q->>R: Validated output quality provenance
  R->>P: Current output permission and masks
  R-->>C: Governed envelope
  R->>API: Terminal audit correlation""",
"pipeline-execution-sequence": """sequenceDiagram
  actor U as Analyst
  participant A as Pipeline API
  participant V as DAG Validator
  participant E as Execution Manager
  participant W as Analytics Worker
  participant R as Result Manager
  U->>A: Revision and typed parameters
  A->>V: Validate cycles ports types and permissions
  V-->>A: Validated plan
  A->>E: Scoped job
  E->>W: Leased authorized attempt
  W->>W: Enforce policy and execute topological nodes
  W->>R: Governed intermediates and output
  R-->>U: Authorized envelope with quality
  W->>E: Attempt completion and audit""",
"mcp-tool-execution-sequence": """sequenceDiagram
  actor C as External client
  participant G as Logical MCP endpoint
  participant T as Tool registry
  participant P as Policy
  participant E as Execution service
  C->>G: Authenticated discovery
  G->>T: Scoped tool list
  T->>P: Authorize disclosure
  T-->>C: Allowed descriptors only
  C->>G: Invoke typed inputs
  G->>P: Reauthorize tool source and exposure
  G->>E: Pinned revision and original caller
  E->>P: Enforce runtime and output constraints
  E-->>C: Governed result and permitted provenance""",
"assistant-execution-sequence": """sequenceDiagram
  actor U as User
  participant A as Analytics Assistant
  participant P as Policy
  participant L as Approved LLM
  participant T as Governed tools
  U->>A: Question in scoped conversation
  A->>P: Authorize context and provider exposure
  A->>L: Minimal approved untrusted context
  L-->>A: Analytical tool proposal
  A->>T: Caller-bound validated tool inputs
  T->>P: Normal execution and output authorization
  T-->>A: Core calculation and evidence
  A->>P: Authorize result exposure to LLM
  A->>L: Approved evidence subset
  L-->>A: Response draft
  A->>A: Evidence and output validation
  A-->>U: Cited result tables charts and warnings""",
"policy-enforcement-sequence": """sequenceDiagram
  participant EP as Enforcement point
  participant AT as Trusted attributes
  participant P as Central policy
  participant R as Runtime
  EP->>AT: Resolve subject tenant resource state
  AT-->>EP: Current trusted attributes
  EP->>P: Subject action resource environment
  P->>P: Organization constraints deny precedence
  P-->>EP: Deny or permit with versioned obligations
  EP->>EP: Reject unenforceable obligations
  EP->>R: Scoped work if permitted
  R->>P: Recheck at execution and delivery
  R-->>EP: Governed outcome and decision correlation""",
"data-lineage": """flowchart LR
  SRC[Source schema and data timestamps] --> MAP[Physical mapping revision]
  MAP --> SEM[Logical and business semantic revision]
  SEM --> MET[Metric revision]
  MET --> PLAN[Query or pipeline revision]
  PLAN --> EX[Execution and algorithm versions]
  EX --> RES[Result quality and artifacts]
  RES --> VIEW[Authorized redacted provenance view]
  POL[Lineage disclosure policy] --> VIEW""",
"deployment-topology": """flowchart TB
  subgraph ENT[Dedicated enterprise processing environment]
    EDGE[TLS ingress and identity boundary]
    CP[Control-plane modular monolith and protocol hosts]
    PG[Dedicated PostgreSQL and protected audit]
    subgraph DP[Single P0 data plane]
      QR[Query process]
      AW[Analytics process]
      BW[Background process]
      ER[Isolated extension runtime]
      ART[Scoped analytical artifacts]
    end
    SEC[Approved secret provider]
    SRC[Read-only enterprise sources]
    EDGE --> CP --> PG
    CP -->|authenticated scoped jobs| QR
    CP --> AW
    CP --> BW
    AW --> ER
    QR --> SRC
    BW --> SRC
    QR --> ART
    AW --> ART
    QR --> SEC
  end
  EXT[Optional approved LLM BI Oracle AI consumers] -. governed ingress or egress .-> EDGE
  FUT[Future additional data plane] -. versioned secure registration .-> CP""",
}


def diagrams() -> None:
    for slug, graph in DIAGRAMS.items():
        put("14-diagrams", slug, f"## Logical design view\n\n```mermaid\n{graph}\n```\n\n## Boundary interpretation\n\nSolid arrows identify labelled responsibilities/data or call flows; dotted arrows identify optional/future capabilities where shown. Management definitions are not analytical data execution, and a process boundary does not grant extra authority. This is target design with P0/P1 annotations, not deployed infrastructure.\n\nReview against [architecture](../03-architecture/architecture-overview.md), [tenant isolation](../04-domain/tenant-isolation.md) and [MVP scope](../12-mvp/mvp-scope.md). Mermaid source is provided; rendering is a separate documentation review step.")
