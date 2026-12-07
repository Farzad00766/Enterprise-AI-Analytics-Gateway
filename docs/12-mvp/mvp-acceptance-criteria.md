# Mvp Acceptance Criteria

Status: draft engineering specification; no production implementation exists.

## Fixture and execution rules

Prepare two synthetic organizations/workspaces, administrator/engineer/analyst/user/service/auditor identities and a known regional-sales dataset in an approved read-only source fixture. Execute the full journey without modifying product source code. Repeat connector-specific query/security assertions for all initial database adapters. Record actual UI/API/protocol evidence; all behavioral tests are currently pending implementation.

| Step / acceptance ID | Action | Observable assertion | Requirements |
|---|---|---|---|
| **AC-MVP-001** | Create an organization | Platform-authorized creator receives an organization ID; unauthorized public enrollment fails | FR-ORG-001..003 |
| **AC-MVP-002** | Create a workspace | Workspace belongs to that organization and cannot bind a foreign organization | FR-WORK-001..003 |
| **AC-MVP-003** | Configure users and permissions | Administrator assigns least-privilege groups with independent read/SQL/publish/AI grants | FR-IDENT-001..003; FR-POLICY-001..003 |
| **AC-MVP-004** | Connect to an enterprise database | Connection uses secret reference, TLS and independently verified read-only source account | FR-CONN-001..003 |
| **AC-MVP-005** | Discover permitted metadata | Only authorized schemas/tables/columns appear; sampling is not implicit | FR-DISC-001..003; FR-CAT-001..003 |
| **AC-MVP-006** | Create a semantic model visually | Physical/logical/business mappings validate grain, columns and relationships | FR-SEM-001..003 |
| **AC-MVP-007** | Define business metrics | Published metric references a validated semantic revision and expected synthetic aggregate | FR-METRIC-001..003 |
| **AC-MVP-008** | Execute semantic queries | Permitted dimensions/metrics return expected fixture values with row/column controls | FR-QUERY-001..003 |
| **AC-MVP-009** | Execute authorized read-only SQL | Dialect-safe bound request succeeds; unsafe statements/functions are rejected | FR-QUERY-001..003; FR-QWB-001..003 |
| **AC-MVP-010** | Design a basic pipeline visually | Input/transform/aggregate/output DAG validates ports and cycles server-side | FR-PIPELINE-001..003; FR-PSTUDIO-001..003 |
| **AC-MVP-011** | Execute the pipeline | Isolated worker records the exact pipeline revision and bounded execution state | FR-EXEC-001..003; FR-PIPELINE-001..003 |
| **AC-MVP-012** | Inspect structured results | Result rows match output schema and quality/freshness labels | FR-RESULT-001..003; FR-TRUST-001..003 |
| **AC-MVP-013** | Generate an analytical MCP tool | No-code authoring pins a source revision, schemas, limits and exposure policy | FR-TOOL-001..003; FR-REG-001..003 |
| **AC-MVP-014** | Publish a logical MCP endpoint | Endpoint binds allowed tools/consumers without a dedicated physical server | FR-MCP-001..003 |
| **AC-MVP-015** | Connect an external MCP client | Selected SDK/spec negotiation and authenticated endpoint access pass actual contract tests | FR-MCP-001..003 |
| **AC-MVP-016** | Execute the analytical tool | Invocation reauthorizes source/tool/output and returns equivalent governed result | FR-MCP-001..003; FR-TOOL-001..003 |
| **AC-MVP-017** | Configure a basic assistant | Choose approved provider/model, tool restrictions, retention and sharing without credentials in UI | FR-ASSIST-001..003; FR-LLM-001..003 |
| **AC-MVP-018** | Ask an analytical question | Assistant proposes only permitted tools within original caller authority | FR-ASSIST-001..003 |
| **AC-MVP-019** | Receive governed results | Calculations come from Analytics Core and response cites accessible execution/result evidence | FR-ASSIST-001..003; FR-RESULT-001..003 |
| **AC-MVP-020** | Display tables and charts | Both views show consistent masked data and quality/freshness warnings | FR-UX-001..003 |
| **AC-MVP-021** | Inspect authorized provenance | Accessible source/revision/timestamp metadata is visible; restricted lineage is redacted | FR-TRUST-001..003 |
| **AC-MVP-022** | Verify audit history | Authorized auditor correlates identity, decision, resource revision, execution and outcome without raw secrets | FR-AUDIT-001..003 |

## Negative release scenarios

| Acceptance ID | Threat / independence | Expected assertion |
|---|---|---|
| **AC-NEG-001** | Unauthorized data | Remove source read permission while keeping tool/resource visible; request denies with no rows |
| **AC-NEG-002** | Cross-tenant access | Replay organization/workspace IDs, result cursors, queue messages and artifact references from a foreign scope; no disclosure/effect |
| **AC-NEG-003** | Unauthorized SQL | A user without sql.execute and an external AI identity with default settings both fail SQL submission |
| **AC-NEG-004** | Operational writes | Attempt DML/DDL, procedures, side-effecting SELECT, COPY/file/network functions and multi-statements on each initial dialect; all denied before effects |
| **AC-NEG-005** | Unauthorized AI exposure | Allow reading but remove metadata/sample/result LLM exposure; no provider request carries protected content |
| **AC-NEG-006** | Unauthorized BI exports | Read-authorized user requests an extract/download without export grant; deny or unavailable capability, with no transfer. P1 adapter tests extend this same gate |
| **AC-NEG-007** | Hidden MCP tools | A client lacking discovery permission never receives tool identifier, description or schema in listings/errors |
| **AC-NEG-008** | Unauthorized tool execution | Invoke a hidden/revoked/policy-changed tool by known ID; execution denies despite an older cached descriptor |
| **AC-NEG-009** | Secret-free exports | Validate synthetic export fixtures and secret-canary sanitizer now; actual export endpoints remain P1 and disabled until tested. No package/log/job may contain credential values |
| **AC-NEG-010** | No LLM | Disable provider configuration/egress; users still connect/model/query/pipeline/publish tools and inspect results; assistant shows unavailable without blocking analytics |
| **AC-NEG-011** | No Oracle AI | Remove Oracle AI connectivity/configuration; the full generic REST/MCP and non-Oracle user journey still works |

## Security and priority interpretation

Every denial is sanitized and auditable and creates no protected output/effect. Export exclusion is a P0 contract/sanitizer invariant, not a requirement to implement P1 configuration export or BI adapters. Unsupported routes remain unavailable/default-deny. P1 adds real export/BI positive integration tests before enabling those capabilities.

Test policy loss, membership revocation between submission/dispatch/delivery, stale/partial labels, quotas/cancellation and restore validation as additional non-functional gates. See [traceability](../02-requirements/requirements-traceability.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
