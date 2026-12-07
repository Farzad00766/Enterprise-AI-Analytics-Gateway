# Apps

Status: engineering foundation only.

- [web-console](web-console/README.md): Browser UI for governed analytical authoring and exploration.
- [control-plane](control-plane/README.md): Modular management API composition root and background-job host entry points.
- [mcp-gateway](mcp-gateway/README.md): MCP protocol adapter over governed tool services.
- [query-runtime](query-runtime/README.md): Isolated query planning and execution host.
- [analytics-worker](analytics-worker/README.md): Isolated analytical and pipeline job execution host.
- [extension-runtime](extension-runtime/README.md): Capability-restricted executable extension host.
- [scheduler](scheduler/README.md): Separate schedule evaluation process submitting authorized analytical jobs.

See [dependency rules](../docs/13-development/dependency-rules.md). No runnable services are created by these directory boundaries.
