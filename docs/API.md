# Retail Operations Copilot API

The live FastAPI contract is available in the [in-app API Explorer](http://localhost:5177/api), [Swagger UI](http://localhost:5177/docs) and [OpenAPI JSON](http://localhost:5177/openapi.json). The direct backend is at `http://localhost:8004`.

Protected endpoints require `Authorization: Bearer <demo-token>`. Local tokens are `demo-manager`, `demo-planner`, `demo-merchandiser` and `demo-admin`; they are not production authentication. Mutations also require `X-Requested-With: retail-copilot`. Replenishment requests require an `Idempotency-Key`.

## HTTP operations

| Method | Path | Purpose | Access |
|---|---|---|---|
| GET | `/api/v1/health` | PostgreSQL readiness and runtime/protocol metadata | Local health |
| GET | `/api/v1/demo-identities` | List synthetic identity labels and workspaces | Public local demo |
| GET | `/api/v1/session` | Resolve bearer identity | Authenticated |
| GET | `/api/v1/workspaces` | List authorized retail workspaces | Authenticated |
| GET | `/api/v1/skus?workspace_id=...` | List synthetic SKUs and workspace stock levels | Authenticated, scoped |
| GET | `/api/v1/capabilities?workspace_id=...` | Discover enabled MCP tools, resource and prompt | Authenticated, live SDK discovery |
| GET | `/api/v1/resources/skus/{sku_id}?workspace_id=...` | Read a scoped SKU inventory MCP resource | Authenticated, scoped |
| POST | `/api/v1/requests` | Run bounded inventory/supplier/replenishment review | Authenticated, scoped, idempotency key |
| GET | `/api/v1/requests/{request_id}?workspace_id=...` | Read review result, MCP invocations and trace | Request owner/workspace |
| POST | `/api/v1/requests/{request_id}/preview` | Create exact reorder or stock-adjustment preview | Authorized manager/planner/admin |
| POST | `/api/v1/approvals/{approval_id}/decision` | Approve or reject the exact action snapshot | Snapshot actor/workspace |
| GET | `/api/v1/history?workspace_id=...` | Read reviews, approvals, local orders, adjustments and audit | Authenticated, scoped |
| POST | `/api/v1/requests/{request_id}/feedback` | Record helpful, incorrect or unsafe feedback | Request owner/workspace |
| GET | `/api/v1/admin/capabilities?workspace_id=...` | Inspect workspace capability policy | Synthetic administrator |
| PATCH | `/api/v1/admin/capabilities/{capability_id}` | Enable/disable a registered capability | Synthetic administrator |
| GET | `/api/v1/telemetry` | Read local HTTP/MCP counters | Synthetic administrator |

## Replenishment request

`POST /api/v1/requests` accepts a JSON request such as:

```json
{
  "workspace_id": "north-store",
  "sku_id": "SKU-1001",
  "question": "What stock and supplier constraints should I review?"
}
```

It returns a typed result with SKU state, supplier terms, priority, suggested quantity, provenance, workflow steps, protocol/template versions, limitation text, request ID, invocation records and correlation ID. Reusing an idempotency key with changed input returns `409`.

## Consequential action lifecycle

`POST /api/v1/requests/{request_id}/preview` binds actor, workspace, SKU, action, quantity, supplier/cost where relevant, reason and current stock into an expiring snapshot. Preview alone has no business effect.

`POST /api/v1/approvals/{approval_id}/decision` accepts `{ "decision": "approve" }` or `{ "decision": "reject" }`. Approval routes to the specific write MCP tool. Reorder creates a PostgreSQL sandbox purchase-order draft and does not contact a supplier. Stock adjustment atomically updates the synthetic stock row and creates an audit record. Approval IDs uniquely protect retries.

## Errors and MCP capabilities

Errors have `{ "error": { "category", "message", "retryable", "correlation_id" } }`. Categories include `authentication_required`, `permission_denied`, `not_found`, `capability_disabled`, `conflict`, `approval_required`, `approval_expired`, `validation`, `provider_contract` and `storage_unavailable`.

The single retail MCP server exposes four read tools (`retail_catalogue`, `inventory_lookup`, `supplier_catalogue`, `replenishment_recommendation`), two approval-bound tools (`submit_reorder`, `stock_adjustment`), the `retail://{workspace_id}/sku/{sku_id}/inventory` resource template and the versioned `replenishment_review` prompt. REST routes do not replace MCP protocol discovery.
