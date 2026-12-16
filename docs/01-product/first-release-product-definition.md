# EAAG Product Definition v1.0 and first-release scope

> **Brand (BRAND-001):** the product is now user-facing branded **ORACLE NEXUS**
> (short **NEXUS**), described as the Enterprise AI Analytics Gateway. This
> approved definition body is preserved verbatim; `EAAG` remains the internal
> engineering identifier during transition. See
> [BRAND-001](../13-development/product-roadmap-decisions.md#brand-001--approved--oracle-nexus-product-naming).

The Product Owner approved the planning baseline and nine delivery decisions. Initial market is Iran with international design. EAAG is an independent, provider-agnostic enterprise AI analytics platform for human business users, AI, BI and enterprise applications. On-premise is the first-release deployment target with future cloud support. Read-only applies to external operational sources. Authorized management of EAAG's own records remains subject to its security controls.

[Approved Product Definition v1.0](https://docs.google.com/document/d/17Jrtmei7f0SU2mbNJiMDUjVZWZKOi9f-hV2fWDL8Ww4/edit) · [Approved roadmap decisions](../13-development/product-roadmap-decisions.md)

| Product decision | Approved meaning and relationships |
|---|---|
| PD-001 | Combine governed analytics and AI in an independent product. |
| PD-002 | Serve AI, BI and enterprise applications as well as human users. |
| PD-003 | Remain LLM-provider agnostic. Oracle AI is optional. |
| PD-004 | Support on-premise and future cloud deployment, with on-premise first. |
| PD-005 | Start in Iran with international design. |
| PD-006 | Initial management-console-only scope, extended by PD-011. |
| PD-007 | Integrate through MCP and REST with common governance. |
| PD-008 | Read-only external operational access, with controlled internal management. |
| PD-009 | Combine specialized engines with EAAG-owned capabilities. Select technologies after evaluation. |
| PD-010 | Standalone operation and optional Neshane IAM integration. |
| PD-011 | Native enterprise analytical assistants, including design, configuration, testing, publication and governed use. Expands PD-006. |

## First release

- Platform administration, IAM, data-source management, connector runtime, catalog and metadata discovery.
- Visual semantic modeling, business metrics and dimensions, governed analytical execution and the analytical capability registry.
- Shared invocation through MCP Streamable HTTP, analytical REST and native assistants. Management REST has separate authorization and responsibilities.
- LLM provider and assistant management, conversational analytics and governed text, KPI, table, chart and provenance presentation.
- Six required sources are PostgreSQL, Microsoft SQL Server, Oracle Database, Excel, CSV and configurable REST API / JSON. PostgreSQL is the reference path. A workspace may configure multiple sources, with one source per execution. Use native pushdown where applicable and isolated local processing for file/API datasets. Configurable REST requires authorized endpoints, authentication, parameters, mapping, pagination and support for API-backed results. Apply egress, redirect and SSRF protections and enforce read-only operation semantics.
- Persian and English, RTL/LTR, localized dates and numbers, accessibility and on-premise assets.

Deferred in the long-term roadmap are the full visual analytical pipeline designer, full composite analytical pipeline runtime, cross-source distributed query federation, advanced dashboard designer, advanced BI integrations, advanced RAG and unstructured knowledge processing, multi-agent collaboration and operational cloud SaaS.

The [legacy product definition](product-definition.md) and [Balanced MVP scope](../12-mvp/mvp-scope.md) retain their engineering context. Product Definition v1.0 and the approved RD decisions govern first-release product scope and delivery sequencing where the legacy documents differ. CSV/Excel/REST are first-release sources and full pipeline delivery is deferred. Applicable architecture, security, historical evidence and readiness requirements continue to govern every affected capability. [Delivery roadmap](../13-development/product-delivery-roadmap.md)
