from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AppError(Exception):
    def __init__(self, category: str, message: str, status: int = 400, retryable: bool = False):
        super().__init__(message)
        self.category = category
        self.message = message
        self.status = status
        self.retryable = retryable


class ErrorDetail(Contract):
    category: str
    message: str
    retryable: bool
    correlation_id: str


class ErrorOut(Contract):
    error: ErrorDetail


class RequestInput(Contract):
    workspace_id: Literal["north-store", "web-store", "south-market"]
    sku_id: Literal["SKU-1001", "SKU-1002", "SKU-2001", "SKU-3001"]
    question: str = Field(default="", max_length=500)


class Source(Contract):
    provider: Literal["retail-operations"]
    label: str
    uri: str
    updated_at: str
    classification: Literal["synthetic"] = "synthetic"


class RetailSku(Contract):
    id: str
    name: str
    category: str
    workspace_id: str
    location: str
    on_hand: int = Field(ge=0)
    reserved: int = Field(ge=0)
    available: int = Field(ge=0)
    reorder_point: int = Field(ge=0)
    target_stock: int = Field(ge=0)
    unit_cost_cents: int = Field(ge=0)
    currency: Literal["USD"] = "USD"


class Supplier(Contract):
    id: str
    name: str
    lead_time_days: int = Field(ge=0)
    minimum_order_units: int = Field(ge=1)
    source: Source


class Recommendation(Contract):
    sku: RetailSku
    supplier: Supplier
    priority: Literal["monitor", "review", "replenish"]
    suggested_reorder_units: int = Field(ge=0)
    rationale: list[str]
    sources: list[Source]
    workflow_steps: list[str]
    protocol_version: str
    template_version: str
    limitations: str


class Capability(Contract):
    id: str
    name: str
    kind: Literal["tool", "resource", "prompt"]
    description: str
    input_schema: dict[str, object]
    uri: str | None = None
    side_effect: bool
    owner: str
    protocol_version: str


class RequestOut(Contract):
    id: str
    actor: str
    workspace_id: str
    status: Literal["completed", "failed"]
    payload: RequestInput
    result: Recommendation | None = None
    error: dict[str, object] | None = None
    created_at: datetime
    correlation_id: str
    invocations: list[dict[str, object]] = Field(default_factory=list)


class ActionPreviewInput(Contract):
    workspace_id: Literal["north-store", "web-store", "south-market"]
    action: Literal["reorder", "stock_adjustment"]
    quantity_delta: int = Field(ge=-500, le=500)
    reason: str = Field(min_length=8, max_length=300)


class ApprovalOut(Contract):
    id: str
    request_id: str
    actor: str
    workspace_id: str
    snapshot: dict[str, object]
    status: str
    created_at: datetime
    expires_at: datetime
    explanation: str


class DecisionInput(Contract):
    decision: Literal["approve", "reject"]


class DecisionOut(Contract):
    status: str
    order_id: str | None = None
    adjustment_id: str | None = None
    duplicate_protected: bool = False


class FeedbackInput(Contract):
    workspace_id: Literal["north-store", "web-store", "south-market"]
    rating: Literal["helpful", "incorrect", "unsafe"]
    reason: str = Field(default="", max_length=500)


class PolicyInput(Contract):
    workspace_id: Literal["north-store", "web-store", "south-market"]
    enabled: bool


class StatusOut(Contract):
    status: str


class HealthOut(Contract):
    status: Literal["ready"]
    database_engine: Literal["PostgreSQL"]
    protocol_version: str
    mcp_sdk: str
    orchestration: str
    mode: str
