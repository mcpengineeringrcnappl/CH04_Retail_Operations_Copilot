from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.api import create_app
from app.domain import PROTOCOL_VERSION
from app.models import Recommendation


class MemoryStore:
    dsn = "test"

    def __init__(self):
        self.requests = {}
        self.actions = []
        self.policy = {"inventory_lookup": True}

    def initialize(self):
        pass

    def guard(self, actor, workspace_id, capability=None):
        from app.domain import authorize
        authorize(actor, workspace_id)

    def create_request(self, actor, payload, key, trace):
        request_id = "retail-request-test"
        if request_id in self.requests:
            return request_id, False
        self.requests[request_id] = {"id": request_id, "actor": actor, "workspace_id": payload["workspace_id"],
                                     "status": "processing", "payload": payload, "result": None, "error": None,
                                     "created_at": datetime.now(timezone.utc), "correlation_id": trace, "invocations": []}
        return request_id, True

    def finish(self, actor, workspace_id, request_id, trace, result=None, error=None):
        self.requests[request_id].update(status="failed" if error else "completed", result=result, error=error)

    def request(self, actor, workspace_id, request_id):
        return self.requests[request_id]

    def create_preview(self, actor, workspace_id, request_id, action, quantity_delta, reason, trace):
        if actor == "demo-merchandiser":
            from app.models import AppError
            raise AppError("permission_denied", "This identity cannot propose writes.", 403)
        return {"id": "approval-test", "request_id": request_id, "actor": actor, "workspace_id": workspace_id,
                "snapshot": {"action": action, "quantity_delta": quantity_delta, "reason": reason},
                "status": "pending", "created_at": datetime.now(timezone.utc),
                "expires_at": datetime.now(timezone.utc), "explanation": "Preview only."}

    def decide(self, actor, approval_id, decision, trace):
        return {"id": approval_id, "request_id": "retail-request-test", "actor": actor,
                "workspace_id": "north-store", "snapshot": {"action": "reorder"}, "status": "approved"}

    def history(self, actor, workspace_id):
        return {"requests": [], "approvals": [], "orders": [], "adjustments": [], "audit": []}

    def feedback(self, request_id, actor, workspace_id, rating, reason):
        return None

    def capabilities(self, workspace_id, include_disabled=False):
        return self.policy

    def set_capability(self, workspace_id, capability, enabled, actor, trace):
        self.policy[capability] = enabled

    def ready(self):
        return None


class FakeAdapter:
    def __init__(self):
        self.actions = []

    async def catalogue(self, actor, workspace_id, trace):
        return [{"name": "inventory_lookup", "kind": "tool", "side_effect": False}]

    async def execute_approved(self, actor, workspace_id, request_id, approval_id, action, trace):
        self.actions.append((actor, approval_id, action))
        return {"order_id": "PO-TEST", "status": "sandbox_order_created", "duplicate_protected": False}


class FakeAgent:
    async def run(self, actor, workspace_id, sku_id, request_id, question, trace):
        return Recommendation(
            sku={"id": sku_id, "name": "Cedar Grove Espresso", "category": "Coffee", "workspace_id": workspace_id,
                 "location": "Aisle 2", "on_hand": 8, "reserved": 2, "available": 6,
                 "reorder_point": 18, "target_stock": 36, "unit_cost_cents": 850},
            supplier={"id": "SUP-101", "name": "Cedar Supply Co.", "lead_time_days": 3,
                      "minimum_order_units": 12, "source": {"provider": "retail-operations", "label": "Supplier catalogue",
                      "uri": "retail://north-store/suppliers/SUP-101", "updated_at": "2026-11-08T09:00:00Z"}},
            priority="replenish", suggested_reorder_units=30, rationale=["Available stock is below the reorder point."],
            sources=[{"provider": "retail-operations", "label": "Inventory ledger", "uri": "retail://north-store/sku/SKU-1001/inventory", "updated_at": "2026-11-08T09:00:00Z"}],
            workflow_steps=["inventory_context", "compose_replenishment_review"], protocol_version=PROTOCOL_VERSION,
            template_version="1.0", limitations="Synthetic review only.",
        )


def client():
    store = MemoryStore()
    adapter = FakeAdapter()
    return TestClient(create_app(store, adapter, FakeAgent())), adapter


def test_openapi_lists_api_and_approval_headers():
    app, _ = client()
    with app:
        schema = app.get("/openapi.json").json()
        assert "/api/v1/requests" in schema["paths"]
        assert "/api/v1/requests/{request_id}/preview" in schema["paths"]
        assert "/api/v1/approvals/{approval_id}/decision" in schema["paths"]
        names = {item["name"] for item in schema["paths"]["/api/v1/approvals/{approval_id}/decision"]["post"]["parameters"]}
        assert "X-Requested-With" in names
        assert app.get("/docs").status_code == 200


def test_workspace_scope_and_merchandiser_write_denial():
    app, _ = client()
    with app:
        assert app.get("/api/v1/workspaces").status_code == 401
        headers = {"Authorization": "Bearer demo-manager"}
        assert [item["id"] for item in app.get("/api/v1/workspaces", headers=headers).json()["workspaces"]] == ["north-store"]
        denied = app.get("/api/v1/skus?workspace_id=web-store", headers=headers)
        assert denied.status_code == 403


def test_request_preview_and_approval_are_separate():
    app, adapter = client()
    with app:
        headers = {"Authorization": "Bearer demo-manager", "X-Requested-With": "retail-copilot",
                   "Idempotency-Key": "retail-idem-key-1"}
        created = app.post("/api/v1/requests", headers=headers,
                           json={"workspace_id": "north-store", "sku_id": "SKU-1001", "question": "Should we replenish?"})
        assert created.status_code == 200, created.text
        request_id = created.json()["id"]
        preview = app.post(f"/api/v1/requests/{request_id}/preview", headers=headers,
                           json={"workspace_id": "north-store", "action": "reorder", "quantity_delta": 30,
                                 "reason": "Restore target stock after low availability"})
        assert preview.status_code == 200, preview.text
        assert preview.json()["status"] == "pending"
        assert adapter.actions == []
        decision = app.post("/api/v1/approvals/approval-test/decision", headers=headers, json={"decision": "approve"})
        assert decision.status_code == 200, decision.text
        assert decision.json()["order_id"] == "PO-TEST"
        assert adapter.actions == [("demo-manager", "approval-test", "reorder")]
