import hashlib
import json
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .domain import CAPABILITY_NAMES, SKUS, WORKSPACES, authorize
from .models import AppError


def now():
    return datetime.now(timezone.utc)


def fingerprint(value: dict) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class Store:
    def __init__(self, dsn: str):
        self.dsn = dsn

    @contextmanager
    def connect(self):
        with psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=5) as db:
            yield db

    def ready(self):
        with self.connect() as db:
            db.execute("SELECT 1")

    def initialize(self):
        with self.connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS retail_requests (
                    id TEXT PRIMARY KEY, actor TEXT NOT NULL, workspace_id TEXT NOT NULL,
                    status TEXT NOT NULL, payload JSONB NOT NULL, result JSONB, error JSONB,
                    payload_hash TEXT NOT NULL, idempotency_key TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL, correlation_id TEXT NOT NULL,
                    UNIQUE(actor, workspace_id, idempotency_key)
                );
                CREATE TABLE IF NOT EXISTS retail_invocations (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    request_id TEXT NOT NULL REFERENCES retail_requests(id), actor TEXT NOT NULL,
                    workspace_id TEXT NOT NULL, method TEXT NOT NULL, outcome TEXT NOT NULL,
                    duration_ms INTEGER NOT NULL, protocol TEXT NOT NULL, correlation_id TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS retail_audit_events (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, actor TEXT NOT NULL,
                    workspace_id TEXT NOT NULL, action TEXT NOT NULL, resource TEXT NOT NULL,
                    outcome TEXT NOT NULL, correlation_id TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL
                );
                CREATE TABLE IF NOT EXISTS retail_feedback (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    request_id TEXT NOT NULL REFERENCES retail_requests(id), actor TEXT NOT NULL,
                    rating TEXT NOT NULL, reason TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL
                );
                CREATE TABLE IF NOT EXISTS retail_capability_policy (
                    workspace_id TEXT NOT NULL, capability TEXT NOT NULL, enabled BOOLEAN NOT NULL,
                    PRIMARY KEY(workspace_id, capability)
                );
                CREATE TABLE IF NOT EXISTS retail_stock_levels (
                    workspace_id TEXT NOT NULL, sku_id TEXT NOT NULL, on_hand INTEGER NOT NULL,
                    reserved INTEGER NOT NULL, updated_at TIMESTAMPTZ NOT NULL,
                    PRIMARY KEY(workspace_id, sku_id)
                );
                CREATE TABLE IF NOT EXISTS retail_approvals (
                    id TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES retail_requests(id),
                    actor TEXT NOT NULL, workspace_id TEXT NOT NULL, snapshot JSONB NOT NULL,
                    snapshot_hash TEXT NOT NULL, status TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL,
                    expires_at TIMESTAMPTZ NOT NULL
                );
                CREATE TABLE IF NOT EXISTS retail_purchase_orders (
                    id TEXT PRIMARY KEY, approval_id TEXT NOT NULL UNIQUE REFERENCES retail_approvals(id),
                    actor TEXT NOT NULL, workspace_id TEXT NOT NULL, sku_id TEXT NOT NULL,
                    quantity INTEGER NOT NULL, supplier_id TEXT NOT NULL, estimated_cost_cents INTEGER NOT NULL,
                    status TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL
                );
                CREATE TABLE IF NOT EXISTS retail_stock_adjustments (
                    id TEXT PRIMARY KEY, approval_id TEXT NOT NULL UNIQUE REFERENCES retail_approvals(id),
                    actor TEXT NOT NULL, workspace_id TEXT NOT NULL, sku_id TEXT NOT NULL,
                    quantity_delta INTEGER NOT NULL, previous_on_hand INTEGER NOT NULL,
                    new_on_hand INTEGER NOT NULL, reason TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL
                );
            """)
            with db.cursor() as cursor:
                cursor.executemany(
                    "INSERT INTO retail_capability_policy(workspace_id,capability,enabled) VALUES(%s,%s,TRUE) ON CONFLICT DO NOTHING",
                    [(workspace_id, capability) for workspace_id in WORKSPACES for capability in CAPABILITY_NAMES],
                )
                cursor.executemany(
                    "INSERT INTO retail_stock_levels(workspace_id,sku_id,on_hand,reserved,updated_at) VALUES(%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                    [(sku["workspace_id"], sku_id, sku["on_hand"], sku["reserved"], now()) for sku_id, sku in SKUS.items()],
                )

    def guard(self, actor: str, workspace_id: str, capability: str | None = None):
        authorize(actor, workspace_id)
        if capability:
            with self.connect() as db:
                row = db.execute("SELECT enabled FROM retail_capability_policy WHERE workspace_id=%s AND capability=%s",
                                 (workspace_id, capability)).fetchone()
            if not row or not row["enabled"]:
                raise AppError("capability_disabled", "This retail capability is disabled by workspace policy.", 409)

    def current_stock(self, workspace_id: str, sku_id: str) -> dict:
        with self.connect() as db:
            row = db.execute("SELECT on_hand,reserved,updated_at FROM retail_stock_levels WHERE workspace_id=%s AND sku_id=%s",
                             (workspace_id, sku_id)).fetchone()
        if not row:
            raise AppError("not_found", "SKU stock is unavailable in this workspace.", 404)
        return row

    def create_request(self, actor: str, payload: dict, key: str, trace: str) -> tuple[str, bool]:
        workspace_id = payload["workspace_id"]
        authorize(actor, workspace_id)
        digest = fingerprint(payload)
        with self.connect() as db:
            previous = db.execute("SELECT id,payload_hash,status FROM retail_requests WHERE actor=%s AND workspace_id=%s AND idempotency_key=%s",
                                  (actor, workspace_id, key)).fetchone()
            if previous:
                if previous["payload_hash"] != digest:
                    raise AppError("conflict", "Idempotency key is bound to different retail input.", 409)
                if previous["status"] == "processing":
                    raise AppError("conflict", "The matching request is still processing. Inspect history before retrying.", 409)
                return previous["id"], False
            request_id = uuid.uuid4().hex
            db.execute("INSERT INTO retail_requests(id,actor,workspace_id,status,payload,payload_hash,idempotency_key,created_at,correlation_id) VALUES(%s,%s,%s,'processing',%s,%s,%s,%s,%s)",
                       (request_id, actor, workspace_id, Jsonb(payload), digest, key, now(), trace))
        return request_id, True

    def finish(self, actor: str, workspace_id: str, request_id: str, trace: str, result=None, error=None):
        status = "failed" if error else "completed"
        with self.connect() as db:
            db.execute("UPDATE retail_requests SET status=%s,result=%s,error=%s WHERE id=%s AND actor=%s AND workspace_id=%s",
                       (status, Jsonb(result) if result is not None else None, Jsonb(error) if error else None, request_id, actor, workspace_id))
            self.audit(db, actor, workspace_id, "replenishment_review", request_id, status, trace)

    def audit(self, db, actor: str, workspace_id: str, action: str, resource: str, outcome: str, trace: str):
        db.execute("INSERT INTO retail_audit_events(actor,workspace_id,action,resource,outcome,correlation_id,created_at) VALUES(%s,%s,%s,%s,%s,%s,%s)",
                   (actor, workspace_id, action, resource, outcome, trace, now()))

    def request(self, actor: str, workspace_id: str, request_id: str) -> dict:
        self.guard(actor, workspace_id)
        with self.connect() as db:
            row = db.execute("SELECT id,actor,workspace_id,status,payload,result,error,created_at,correlation_id FROM retail_requests WHERE id=%s AND actor=%s AND workspace_id=%s",
                             (request_id, actor, workspace_id)).fetchone()
            if not row:
                raise AppError("not_found", "Request is not available in this workspace.", 404)
            row["invocations"] = list(db.execute("SELECT method,outcome,duration_ms,protocol,correlation_id FROM retail_invocations WHERE request_id=%s AND actor=%s AND workspace_id=%s ORDER BY id",
                                                   (request_id, actor, workspace_id)))
            return row

    def record_invocation(self, request_id: str, actor: str, workspace_id: str, method: str,
                          outcome: str, duration_ms: int, protocol: str, trace: str):
        with self.connect() as db:
            db.execute("INSERT INTO retail_invocations(request_id,actor,workspace_id,method,outcome,duration_ms,protocol,correlation_id) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
                       (request_id, actor, workspace_id, method, outcome, duration_ms, protocol, trace))

    def create_preview(self, actor: str, workspace_id: str, request_id: str, action: str,
                       quantity_delta: int, reason: str, trace: str) -> dict:
        record = self.request(actor, workspace_id, request_id)
        if record["status"] != "completed":
            raise AppError("conflict", "Only a completed inventory review can be previewed.", 409)
        if action == "reorder" and quantity_delta <= 0:
            raise AppError("validation", "A reorder quantity must be positive.", 422)
        if action == "stock_adjustment" and quantity_delta == 0:
            raise AppError("validation", "A stock adjustment must be non-zero.", 422)
        capability = "submit_reorder" if action == "reorder" else "stock_adjustment"
        self.guard(actor, workspace_id, capability)
        if actor not in {"demo-manager", "demo-planner", "demo-admin"}:
            raise AppError("permission_denied", "This identity may review inventory but cannot propose a consequential write.", 403)
        recommendation = record["result"]
        sku = recommendation["sku"]
        stock = self.current_stock(workspace_id, sku["id"])
        if action == "stock_adjustment" and stock["on_hand"] + quantity_delta < stock["reserved"]:
            raise AppError("validation", "Adjustment would reduce on-hand stock below reserved units.", 422)
        supplier = recommendation["supplier"] if action == "reorder" else None
        snapshot = {"action": action, "workspace_id": workspace_id, "sku_id": sku["id"], "sku_name": sku["name"],
                    "quantity_delta": quantity_delta, "supplier_id": supplier["id"] if supplier else None,
                    "supplier_name": supplier["name"] if supplier else None, "unit_cost_cents": sku["unit_cost_cents"],
                    "estimated_cost_cents": quantity_delta * sku["unit_cost_cents"] if action == "reorder" else None,
                    "reason": reason, "previous_on_hand": stock["on_hand"]}
        approval_id = uuid.uuid4().hex
        created = now()
        expires = created + timedelta(minutes=10)
        with self.connect() as db:
            db.execute("INSERT INTO retail_approvals(id,request_id,actor,workspace_id,snapshot,snapshot_hash,status,created_at,expires_at) VALUES(%s,%s,%s,%s,%s,%s,'pending',%s,%s)",
                       (approval_id, request_id, actor, workspace_id, Jsonb(snapshot), fingerprint(snapshot), created, expires))
            self.audit(db, actor, workspace_id, "preview_retail_action", approval_id, "pending", trace)
        return {"id": approval_id, "request_id": request_id, "actor": actor, "workspace_id": workspace_id,
                "snapshot": snapshot, "status": "pending", "created_at": created, "expires_at": expires,
                "explanation": "Preview only. No supplier is contacted and no stock is changed until an authorized confirmation."}

    def decide(self, actor: str, approval_id: str, decision: str, trace: str) -> dict:
        with self.connect() as db:
            row = db.execute("SELECT * FROM retail_approvals WHERE id=%s AND actor=%s FOR UPDATE", (approval_id, actor)).fetchone()
            if not row:
                raise AppError("not_found", "Approval is unavailable to this identity.", 404)
            authorize(actor, row["workspace_id"])
            target = "approved" if decision == "approve" else "rejected"
            if row["status"] == target or row["status"] == "executed" and target == "approved":
                return row
            if row["status"] != "pending":
                raise AppError("conflict", "This approval already has a different decision.", 409)
            if row["expires_at"] <= now():
                raise AppError("approval_expired", "This preview expired; create a new one.", 409)
            db.execute("UPDATE retail_approvals SET status=%s WHERE id=%s", (target, approval_id))
            self.audit(db, actor, row["workspace_id"], "retail_action_decision", approval_id, target, trace)
            return {**row, "status": target}

    def execute_approved(self, actor: str, workspace_id: str, approval_id: str, expected_action: str, trace: str) -> dict:
        capability = "submit_reorder" if expected_action == "reorder" else "stock_adjustment"
        self.guard(actor, workspace_id, capability)
        with self.connect() as db:
            row = db.execute("SELECT * FROM retail_approvals WHERE id=%s AND actor=%s AND workspace_id=%s FOR UPDATE",
                             (approval_id, actor, workspace_id)).fetchone()
            if not row or row["status"] not in {"approved", "executed"}:
                raise AppError("approval_required", "An authorized preview decision is required.", 403)
            snapshot = row["snapshot"]
            if snapshot["action"] != expected_action:
                raise AppError("permission_denied", "Approval action does not match this retail tool.", 403)
            if expected_action == "reorder":
                existing = db.execute("SELECT id FROM retail_purchase_orders WHERE approval_id=%s", (approval_id,)).fetchone()
                if existing:
                    return {"order_id": existing["id"], "status": "sandbox_order_created", "duplicate_protected": True}
                if row["status"] != "approved" or row["expires_at"] <= now():
                    raise AppError("approval_expired", "Reorder approval expired before execution.", 409)
                effect_id = f"PO-{uuid.uuid4().hex[:12].upper()}"
                db.execute("INSERT INTO retail_purchase_orders(id,approval_id,actor,workspace_id,sku_id,quantity,supplier_id,estimated_cost_cents,status,created_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,'sandbox-draft',%s)",
                           (effect_id, approval_id, actor, workspace_id, snapshot["sku_id"], snapshot["quantity_delta"], snapshot["supplier_id"], snapshot["estimated_cost_cents"], now()))
                output = {"order_id": effect_id, "status": "sandbox_order_created", "duplicate_protected": False}
            else:
                existing = db.execute("SELECT id FROM retail_stock_adjustments WHERE approval_id=%s", (approval_id,)).fetchone()
                if existing:
                    return {"adjustment_id": existing["id"], "status": "stock_adjusted", "duplicate_protected": True}
                if row["status"] != "approved" or row["expires_at"] <= now():
                    raise AppError("approval_expired", "Stock adjustment approval expired before execution.", 409)
                stock = db.execute("SELECT on_hand,reserved FROM retail_stock_levels WHERE workspace_id=%s AND sku_id=%s FOR UPDATE",
                                   (workspace_id, snapshot["sku_id"])).fetchone()
                updated = stock["on_hand"] + snapshot["quantity_delta"]
                if updated < stock["reserved"] or updated < 0:
                    raise AppError("conflict", "Current reserved quantity no longer permits this stock adjustment.", 409)
                effect_id = f"ADJ-{uuid.uuid4().hex[:12].upper()}"
                db.execute("UPDATE retail_stock_levels SET on_hand=%s,updated_at=%s WHERE workspace_id=%s AND sku_id=%s",
                           (updated, now(), workspace_id, snapshot["sku_id"]))
                db.execute("INSERT INTO retail_stock_adjustments(id,approval_id,actor,workspace_id,sku_id,quantity_delta,previous_on_hand,new_on_hand,reason,created_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                           (effect_id, approval_id, actor, workspace_id, snapshot["sku_id"], snapshot["quantity_delta"], stock["on_hand"], updated, snapshot["reason"], now()))
                output = {"adjustment_id": effect_id, "status": "stock_adjusted", "duplicate_protected": False}
            db.execute("UPDATE retail_approvals SET status='executed' WHERE id=%s", (approval_id,))
            self.audit(db, actor, workspace_id, expected_action, effect_id, "executed", trace)
            return output

    def history(self, actor: str, workspace_id: str) -> dict:
        self.guard(actor, workspace_id)
        with self.connect() as db:
            requests = list(db.execute("SELECT id,status,payload->>'sku_id' AS sku_id,created_at,correlation_id FROM retail_requests WHERE actor=%s AND workspace_id=%s ORDER BY created_at DESC LIMIT 50", (actor, workspace_id)))
            approvals = list(db.execute("SELECT id,request_id,status,created_at,expires_at,snapshot FROM retail_approvals WHERE actor=%s AND workspace_id=%s ORDER BY created_at DESC LIMIT 50", (actor, workspace_id)))
            orders = list(db.execute("SELECT id,sku_id,quantity,supplier_id,status,created_at FROM retail_purchase_orders WHERE actor=%s AND workspace_id=%s ORDER BY created_at DESC LIMIT 50", (actor, workspace_id)))
            adjustments = list(db.execute("SELECT id,sku_id,quantity_delta,previous_on_hand,new_on_hand,created_at FROM retail_stock_adjustments WHERE actor=%s AND workspace_id=%s ORDER BY created_at DESC LIMIT 50", (actor, workspace_id)))
            audit = list(db.execute("SELECT action,resource,outcome,correlation_id,created_at FROM retail_audit_events WHERE actor=%s AND workspace_id=%s ORDER BY id DESC LIMIT 50", (actor, workspace_id)))
        return {"requests": requests, "approvals": approvals, "orders": orders, "adjustments": adjustments, "audit": audit}

    def feedback(self, request_id: str, actor: str, workspace_id: str, rating: str, reason: str):
        self.request(actor, workspace_id, request_id)
        with self.connect() as db:
            db.execute("INSERT INTO retail_feedback(request_id,actor,rating,reason,created_at) VALUES(%s,%s,%s,%s,%s)",
                       (request_id, actor, rating, reason, now()))

    def capabilities(self, workspace_id: str, include_disabled: bool = False) -> dict[str, bool]:
        with self.connect() as db:
            rows = db.execute("SELECT capability,enabled FROM retail_capability_policy WHERE workspace_id=%s", (workspace_id,))
            result = {row["capability"]: row["enabled"] for row in rows}
        return result if include_disabled else {name: enabled for name, enabled in result.items() if enabled}

    def set_capability(self, workspace_id: str, capability: str, enabled: bool, actor: str, trace: str):
        if actor != "demo-admin":
            raise AppError("permission_denied", "Only the synthetic administrator can manage capabilities.", 403)
        if capability not in CAPABILITY_NAMES:
            raise AppError("not_found", "Capability is not registered.", 404)
        with self.connect() as db:
            db.execute("UPDATE retail_capability_policy SET enabled=%s WHERE workspace_id=%s AND capability=%s", (enabled, workspace_id, capability))
            self.audit(db, actor, workspace_id, "capability_policy", capability, "enabled" if enabled else "disabled", trace)