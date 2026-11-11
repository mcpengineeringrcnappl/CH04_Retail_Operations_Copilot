from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.domain import SKUS, authorize, get_sku, replenishment_recommendation
from app.models import ActionPreviewInput, AppError, RequestInput
from app.store import fingerprint


class StockFixture:
    def current_stock(self, workspace_id, sku_id):
        sku = SKUS[sku_id]
        return {"on_hand": sku["on_hand"], "reserved": sku["reserved"], "updated_at": datetime.now(timezone.utc)}


def test_workspace_and_sku_scope_are_enforced():
    assert authorize("demo-manager", "north-store")["role"] == "store manager"
    with pytest.raises(AppError) as error:
        authorize("demo-manager", "web-store")
    assert error.value.status == 403
    with pytest.raises(AppError) as error:
        get_sku("SKU-2001", "north-store")
    assert error.value.status == 403


def test_replenishment_rule_uses_available_stock_and_supplier_terms():
    low = replenishment_recommendation("SKU-1001", "north-store", StockFixture())
    assert low["priority"] == "replenish"
    assert low["sku"]["available"] == 6
    assert low["suggested_reorder_units"] == 30
    assert low["supplier"]["minimum_order_units"] == 12
    assert low["supplier"]["source"]["classification"] == "synthetic"

    healthy = replenishment_recommendation("SKU-1002", "north-store", StockFixture())
    assert healthy["priority"] == "monitor"
    assert healthy["suggested_reorder_units"] == 0


def test_contracts_reject_unknown_skus_and_extra_request_fields():
    with pytest.raises(ValidationError):
        RequestInput(workspace_id="north-store", sku_id="SKU-1001", arbitrary_url="https://example.invalid")
    with pytest.raises(ValidationError):
        ActionPreviewInput(workspace_id="north-store", action="reorder", quantity_delta=0, reason="bad")
    with pytest.raises(AppError):
        get_sku("SKU-9999", "north-store")


def test_idempotency_fingerprint_is_stable():
    assert fingerprint({"sku": "SKU-1001", "workspace": "north-store"}) == fingerprint({"workspace": "north-store", "sku": "SKU-1001"})
    assert fingerprint({"sku": "SKU-1001"}) != fingerprint({"sku": "SKU-1002"})
