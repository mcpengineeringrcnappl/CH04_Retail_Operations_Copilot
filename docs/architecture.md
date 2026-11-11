# Retail Operations Copilot Architecture

```mermaid
flowchart LR
  U[Retail manager or planner] --> UI[React + TypeScript]
  UI --> API[FastAPI host / BFF]
  API --> AUTH[Identity and workspace policy]
  API --> GRAPH[LangGraph read-only review]
  GRAPH --> LC[LangChain tools and source Documents]
  LC --> MCP[Official MCP stdio client]
  MCP --> SERVER[Retail MCP server]
  SERVER --> DOMAIN[SKU inventory, supplier and policy fixtures]
  API --> DB[(PostgreSQL requests, approvals, local effects and audit)]
  DB --> SERVER
  GRAPH --> RESULT[Recommendation, sources and trace]
  RESULT --> UI
  UI --> PREVIEW[Exact action preview]
  PREVIEW --> DECISION[Human approve or reject]
  DECISION --> WRITE[Approval-bound MCP write tool]
```

## Boundaries

- React selects the synthetic identity/workspace and renders sources and action snapshots; it is not the authorization boundary.
- FastAPI checks the bearer identity and workspace, validates SKU ownership, persists idempotent reviews, creates expiring previews, and enforces the decision path.
- `RetailOperationsAgent` has a fixed three-stage LangGraph: inventory lookup, supplier lookup, replenishment rule, then typed composition. Its LangChain tool wrapper allows reads only.
- `retail_mcp.py` is the domain server module. The adapter opens an official version-negotiated MCP stdio session with actor/workspace context.
- The MCP server owns tools, SKU resource and prompt. Side-effect tools require a persisted approval ID and execute only the action encoded in its snapshot.
- PostgreSQL stores current demo stock, request/invocation records, approvals, local sandbox orders, stock adjustments, feedback, capability policy and audit events.
- OpenTelemetry emits local HTTP/MCP spans, request counters and latency measurements. No external exporter is configured.

All inventory, supplier, cost, order and adjustment values are synthetic. Approving an order produces a local draft; it does not send an order to a supplier. A real deployment requires validated identity, policy review, migrations, secrets, retention, recovery, load/SLO testing and retail-domain acceptance.
