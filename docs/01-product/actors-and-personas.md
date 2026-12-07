# Actors And Personas

Status: draft engineering specification; no production implementation exists.

| Actor | Authorized responsibilities | Non-implied rights |
|---|---|---|
| Platform operator | Deployment, bootstrap, availability | Enterprise data reading |
| Organization administrator | Membership, organization policies, sharing | Relaxing platform constraints |
| Workspace administrator | Workspace configuration and grants | Other workspace data |
| Data engineer | Connections, discovery, mappings | Sampling/export by connection ownership |
| Analyst | Models, metrics, queries, pipelines | Publishing or AI exposure automatically |
| Business user | Published analytics and basic exploration | SQL or model editing |
| Service/MCP/BI client | Explicit consumer scopes and resource grants | Acting as platform administrator |
| Internal assistant | Caller-restricted analytical tool proposals | Independent elevated authority |

Membership, roles and attributes combine with source, execution and output policies. Separation of duties must prevent an editor from implicitly approving their own elevated installation.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
