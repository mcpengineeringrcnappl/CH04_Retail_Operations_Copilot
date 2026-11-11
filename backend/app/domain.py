from datetime import datetime, timezone

from .models import AppError, RetailSku

PROTOCOL_VERSION = "2026-07-28"
FIXTURE_UPDATED_AT = "2026-11-08T09:00:00Z"

WORKSPACES = {
    "north-store": {"id": "north-store", "name": "Northline Market - Store 14", "region": "Portland, synthetic"},
    "web-store": {"id": "web-store", "name": "Northline Market - Online", "region": "Digital storefront, synthetic"},
    "south-market": {"id": "south-market", "name": "Northline Market - Store 22", "region": "Austin, synthetic"},
}

IDENTITIES = {
    "demo-manager": {"id": "manager-14", "name": "Jamie Park", "role": "store manager", "workspaces": ["north-store"]},
    "demo-planner": {"id": "planner-01", "name": "Riley Chen", "role": "inventory planner", "workspaces": ["north-store", "web-store", "south-market"]},
    "demo-merchandiser": {"id": "merch-01", "name": "Alex Morgan", "role": "merchandiser", "workspaces": ["north-store", "web-store"]},
    "demo-admin": {"id": "admin-01", "name": "Taylor Quinn", "role": "administrator", "workspaces": list(WORKSPACES)},
}

SUPPLIERS = {
    "SUP-101": {"id": "SUP-101", "name": "Cedar Supply Co.", "lead_time_days": 3, "minimum_order_units": 12},
    "SUP-204": {"id": "SUP-204", "name": "Sunbeam Pantry Wholesale", "lead_time_days": 5, "minimum_order_units": 8},
    "SUP-310": {"id": "SUP-310", "name": "Harbor Goods Distribution", "lead_time_days": 4, "minimum_order_units": 10},
}

SKUS = {
    "SKU-1001": {"id": "SKU-1001", "name": "Cedar Grove Espresso - 12 oz", "category": "Coffee", "workspace_id": "north-store", "location": "Aisle 02 - Bay C", "on_hand": 8, "reserved": 2, "reorder_point": 18, "target_stock": 36, "unit_cost_cents": 850, "supplier_id": "SUP-101"},
    "SKU-1002": {"id": "SKU-1002", "name": "Sunbeam Oat Cookies - 6 pack", "category": "Pantry", "workspace_id": "north-store", "location": "Aisle 05 - Bay A", "on_hand": 29, "reserved": 2, "reorder_point": 10, "target_stock": 24, "unit_cost_cents": 425, "supplier_id": "SUP-204"},
    "SKU-2001": {"id": "SKU-2001", "name": "Harbor Olive Oil - 500 ml", "category": "Pantry", "workspace_id": "web-store", "location": "Fulfilment - Zone W1", "on_hand": 4, "reserved": 1, "reorder_point": 12, "target_stock": 30, "unit_cost_cents": 1120, "supplier_id": "SUP-310"},
    "SKU-3001": {"id": "SKU-3001", "name": "Cedar Grove Espresso - 12 oz", "category": "Coffee", "workspace_id": "south-market", "location": "Aisle 01 - Bay B", "on_hand": 21, "reserved": 3, "reorder_point": 16, "target_stock": 32, "unit_cost_cents": 850, "supplier_id": "SUP-101"},
}

CAPABILITY_NAMES = {
    "retail_catalogue": "tool", "inventory_lookup": "tool", "supplier_catalogue": "tool",
    "replenishment_recommendation": "tool", "submit_reorder": "tool", "stock_adjustment": "tool",
    "sku_inventory": "resource", "replenishment_review": "prompt",
}
SIDE_EFFECT_CAPABILITIES = {"submit_reorder", "stock_adjustment"}


def authorize(actor: str, workspace_id: str) -> dict:
    identity = IDENTITIES.get(actor)
    if not identity or workspace_id not in identity["workspaces"]:
        raise AppError("permission_denied", "This identity is not authorized for the selected retail workspace.", 403)
    return identity


def get_sku(sku_id: str, workspace_id: str) -> dict:
    item = SKUS.get(sku_id)
    if not item:
        raise AppError("not_found", "SKU is not in the synthetic catalogue.", 404)
    if item["workspace_id"] != workspace_id:
        raise AppError("permission_denied", "This SKU belongs to another workspace.", 403)
    return item


def source(label: str, uri: str) -> dict:
    return {"provider": "retail-operations", "label": label, "uri": uri,
            "updated_at": FIXTURE_UPDATED_AT, "classification": "synthetic"}


def inventory_lookup(sku_id: str, workspace_id: str, store) -> dict:
    sku = get_sku(sku_id, workspace_id)
    stock = store.current_stock(workspace_id, sku_id)
    stock["updated_at"] = stock["updated_at"].isoformat()
    return {"sku": {key: sku[key] for key in ("id", "name", "category", "workspace_id", "location", "reorder_point", "target_stock", "unit_cost_cents")},
            **stock, "available": stock["on_hand"] - stock["reserved"],
            "source": source("Synthetic store stock ledger", f"retail://{workspace_id}/sku/{sku_id}/inventory")}


def supplier_catalogue(sku_id: str, workspace_id: str) -> dict:
    sku = get_sku(sku_id, workspace_id)
    supplier = SUPPLIERS[sku["supplier_id"]]
    return {"supplier": supplier,
            "source": source("Synthetic approved supplier catalogue", f"retail://{workspace_id}/suppliers/{supplier['id']}")}


def replenishment_recommendation(sku_id: str, workspace_id: str, store) -> dict:
    inventory = inventory_lookup(sku_id, workspace_id, store)
    supplier_part = supplier_catalogue(sku_id, workspace_id)
    sku = inventory["sku"]
    available = inventory["available"]
    suggested = max(0, sku["target_stock"] - available)
    priority = "replenish" if available <= max(1, sku["reorder_point"] // 2) else "review" if available <= sku["reorder_point"] else "monitor"
    rationale = [f"Available units are {available}; the synthetic reorder point is {sku['reorder_point']}."]
    if suggested and suggested < supplier_part["supplier"]["minimum_order_units"]:
        rationale.append("Suggested quantity is below the supplier's minimum order; a planner must review it.")
    retail_sku = {**sku, "on_hand": inventory["on_hand"], "reserved": inventory["reserved"],
                  "available": available, "currency": "USD"}
    supplier = {**supplier_part["supplier"], "source": supplier_part["source"]}
    return {"sku": retail_sku, "supplier": supplier, "priority": priority,
            "suggested_reorder_units": suggested, "rationale": rationale,
            "source": source("Replenishment policy fixture v1", f"retail://{workspace_id}/policies/replenishment-v1")}


def sku_inventory_resource(sku_id: str, workspace_id: str, store) -> dict:
    return {**inventory_lookup(sku_id, workspace_id, store),
            "supplier": supplier_catalogue(sku_id, workspace_id)["supplier"],
            "captured_at": datetime.now(timezone.utc).isoformat()}


def as_retail_sku(sku_id: str, workspace_id: str, store) -> RetailSku:
    summary = inventory_lookup(sku_id, workspace_id, store)
    return RetailSku.model_validate({**summary["sku"], "on_hand": summary["on_hand"],
                                     "reserved": summary["reserved"], "available": summary["available"],
                                     "currency": "USD"})


class RetailDomain:
    def __init__(self, store, actor: str, workspace_id: str, trace: str):
        authorize(actor, workspace_id)
        self.store = store
        self.actor = actor
        self.workspace_id = workspace_id
        self.trace = trace

    def catalogue(self) -> dict:
        self.store.guard(self.actor, self.workspace_id, "retail_catalogue")
        items = [get_sku(sku_id, self.workspace_id) for sku_id, sku in SKUS.items() if sku["workspace_id"] == self.workspace_id]
        return {"workspace": WORKSPACES[self.workspace_id], "skus": items,
                "source": source("Synthetic retail SKU catalogue", f"retail://{self.workspace_id}/catalogue")}

    def inventory(self, sku_id: str) -> dict:
        return inventory_lookup(sku_id, self.workspace_id, self.store)

    def suppliers(self, sku_id: str) -> dict:
        return supplier_catalogue(sku_id, self.workspace_id)

    def recommendation(self, sku_id: str) -> dict:
        return replenishment_recommendation(sku_id, self.workspace_id, self.store)

    def resource(self, sku_id: str) -> dict:
        return sku_inventory_resource(sku_id, self.workspace_id, self.store)
