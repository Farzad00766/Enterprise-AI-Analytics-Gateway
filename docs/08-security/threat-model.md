# Threat Model

Status: draft engineering specification; no production implementation exists.

## Assets and adversaries

Protect enterprise data, metadata, identities, credentials, definitions, analytical results, conversations and audit evidence against malicious consumers, compromised source content, untrusted extensions and operator mistakes. Deployment operators are privileged but must not receive implicit data-read authority.

| Threat | Entry point | Required mitigation | Test evidence |
|---|---|---|---|
| Cross-tenant leakage | Forged scope or reused DB/cache/queue/object context | membership-bound scope, RLS, scoped keys and current delivery policy | foreign IDs, cursors, pool resets |
| SQL injection / unsafe functions | Parameters, SQL text, driver dialect gaps | AST allowlist, binding, read-only source role and runtime quotas | nested statements, UDF/file/network functions |
| Privilege escalation | Owner, assistant, publisher or service identity confusion | intersection of caller and resource constraints; deny precedence | revocation during execution and self-grant attempts |
| Secret exposure | DSNs, exports, logs, errors and plugins | brokered references, redaction and least-privilege handles | canary secret scanning and handle replay |
| Prompt injection / exfiltration | Source text, tool outputs and provider egress | untrusted context, allowed tool schemas and independent exposure grants | injected instructions and blocked provider fallback |
| Malicious plugins | Supply chain and host capability inheritance | integrity, quarantine and enforced sandbox/broker | host FS/network/process breakout |
| SSRF / unsafe connectors | Host, redirects, DNS and driver options | egress allowlists and scheme/option validation | metadata endpoint and rebinding fixtures |
| Unauthorized BI exports | Download, extraction and refresh paths | independent export/destination/caching authorization | read-only principal export attempt |
| Cache information leakage | Policy-insensitive result/descriptor cache | tenant/revision/policy keys and read reauthorization | permission change and shared cache replay |
| Unauthorized analytical events | Subscriptions, payloads and webhook destinations | recipient-specific payload policy and delivery grants | revoked subscriber and foreign destination |
| Resource exhaustion | Expensive joins, fan-out DAGs, model loops and retries | quotas, bounded retries, cancellation and admission control | timeout, memory pressure and queue flooding |

## Residual risks

Revocation cannot recall externally exported bytes. Database functions, cross-source rewrites, sandbox escapes and LLM inference require technology-specific review. Deny unsupported capabilities until validated. The [open register](../13-development/open-issues-and-validation.md) tracks owners and gates.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
