import argparse
import json
import os

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ToolError
from mcp.types import ToolAnnotations
from pydantic import JsonValue

from .domain import CAPABILITY_NAMES, RetailDomain
from .models import AppError
from .store import Store

READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False)


def build_server(domain: RetailDomain):
    server = MCPServer("Retail Operations Copilot", version="1.0.0",
                       instructions="Synthetic retail fixtures only. Inventory reads are scoped. Reorder and adjustment tools require an approved action snapshot; never contact a supplier.")

    def invoke(capability, function, *args):
        try:
            domain.store.guard(domain.actor, domain.workspace_id, capability)
            return function(*args)
        except AppError as error:
            raise ToolError(json.dumps({"category": error.category, "message": error.message,
                                        "status": error.status, "retryable": error.retryable})) from error

    @server.tool(annotations=READ_ONLY, structured_output=True)
    def retail_catalogue() -> dict[str, JsonValue]:
        """List the synthetic SKU catalogue for the server-scoped workspace."""
        return invoke("retail_catalogue", domain.catalogue)

    @server.tool(annotations=READ_ONLY, structured_output=True)
    def inventory_lookup(sku_id: str) -> dict[str, JsonValue]:
        """Read workspace-scoped on-hand, reserved and available SKU quantities."""
        return invoke("inventory_lookup", domain.inventory, sku_id)

    @server.tool(annotations=READ_ONLY, structured_output=True)
    def supplier_catalogue(sku_id: str) -> dict[str, JsonValue]:
        """Read approved synthetic supplier terms and ordering constraints for one SKU."""
        return invoke("supplier_catalogue", domain.suppliers, sku_id)

    @server.tool(annotations=READ_ONLY, structured_output=True)
    def replenishment_recommendation(sku_id: str) -> dict[str, JsonValue]:
        """Calculate an advisory reorder quantity from current stock and target stock."""
        return invoke("replenishment_recommendation", domain.recommendation, sku_id)

    @server.tool(annotations=WRITE, structured_output=True)
    def submit_reorder(approval_id: str) -> dict[str, JsonValue]:
        """Create a local sandbox purchase-order draft from an approved snapshot; no supplier is contacted."""
        try:
            return domain.store.execute_approved(domain.actor, domain.workspace_id, approval_id, "reorder", domain.trace)
        except AppError as error:
            raise ToolError(json.dumps({"category": error.category, "message": error.message,
                                        "status": error.status, "retryable": error.retryable})) from error

    @server.tool(annotations=WRITE, structured_output=True)
    def stock_adjustment(approval_id: str) -> dict[str, JsonValue]:
        """Apply an approved synthetic stock adjustment with transaction and audit evidence."""
        try:
            return domain.store.execute_approved(domain.actor, domain.workspace_id, approval_id, "stock_adjustment", domain.trace)
        except AppError as error:
            raise ToolError(json.dumps({"category": error.category, "message": error.message,
                                        "status": error.status, "retryable": error.retryable})) from error

    @server.resource("retail://{workspace_id}/sku/{sku_id}/inventory", name="sku_inventory", mime_type="application/json")
    def sku_inventory(workspace_id: str, sku_id: str) -> str:
        try:
            if workspace_id != domain.workspace_id:
                raise AppError("permission_denied", "Resource workspace does not match the authorized session.", 403)
            domain.store.guard(domain.actor, domain.workspace_id, "sku_inventory")
            return json.dumps(domain.resource(sku_id))
        except AppError as error:
            raise ResourceError(error.message) from error

    @server.prompt(name="replenishment_review")
    def replenishment_review(category: str) -> str:
        """Return the reviewed retail exception prompt template, version 1.0."""
        domain.store.guard(domain.actor, domain.workspace_id, "replenishment_review")
        if len(category) > 40:
            raise ToolError("Category label is too long.")
        return ("Replenishment review v1.0: separate inventory facts from proposed actions, show source freshness and "
                "supplier constraints, and require explicit approval before a reorder or stock adjustment. "
                f"Synthetic category: {category}.")

    if len(CAPABILITY_NAMES) != 8:
        raise RuntimeError("Retail MCP registry does not match its declarations")
    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--actor", choices=["demo-manager", "demo-planner", "demo-merchandiser", "demo-admin"], required=True)
    parser.add_argument("--workspace", choices=["north-store", "web-store", "south-market"], required=True)
    parser.add_argument("--trace", required=True)
    args = parser.parse_args()
    domain = RetailDomain(Store(os.environ["DATABASE_URL"]), args.actor, args.workspace, args.trace)
    build_server(domain).run(transport="stdio")


if __name__ == "__main__":
    main()