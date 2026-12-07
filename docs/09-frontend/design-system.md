# Design System

Status: draft engineering specification; no production implementation exists.

## Components and constraints

Provide accessible forms, tables, dialogs, graph controls, diagnostic panels, status badges and chart legends. Use tokens for spacing, typography, focus, contrast and severity. Display stale/partial/unknown freshness in text, not color alone. Respect keyboard/screen-reader access and reduced motion.

shadcn/ui/Tailwind/ECharts are candidates, not an installed design system. Validate licenses, chart accessibility and large-table behavior. Render untrusted markdown/content safely; raw HTML from models/tools is forbidden. Shared components never make authorization decisions.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
