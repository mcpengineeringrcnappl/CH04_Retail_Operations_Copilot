import os
import sys
from pathlib import Path

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from app.domain import PROTOCOL_VERSION


def server_params(actor="demo-manager", workspace="north-store"):
    return StdioServerParameters(
        command=sys.executable,
        cwd=Path(__file__).resolve().parents[1],
        args=["-m", "app.retail_mcp", "--actor", actor, "--workspace", workspace, "--trace", "protocol-test"],
        env={"DATABASE_URL": os.environ["DATABASE_URL"], "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1"},
    )


@pytest.mark.asyncio
async def test_official_sdk_discovers_retail_tools_resources_and_prompt():
    async with Client(server_params(), read_timeout_seconds=5) as client:
        assert client.protocol_version == PROTOCOL_VERSION
        tools = (await client.list_tools()).tools
        by_name = {item.name: item for item in tools}
        assert set(by_name) == {"retail_catalogue", "inventory_lookup", "supplier_catalogue",
                                "replenishment_recommendation", "submit_reorder", "stock_adjustment"}
        assert by_name["inventory_lookup"].annotations.read_only_hint is True
        assert by_name["submit_reorder"].annotations.read_only_hint is False
        assert any(item.name == "sku_inventory" for item in (await client.list_resource_templates()).resource_templates)
        assert any(item.name == "replenishment_review" for item in (await client.list_prompts()).prompts)
        inventory = await client.call_tool("inventory_lookup", {"sku_id": "SKU-1001"})
        assert inventory.is_error is False
        assert inventory.structured_content["available"] == 6
        prompt = await client.get_prompt("replenishment_review", {"category": "Coffee"})
        assert prompt.messages
        resource = await client.read_resource("retail://north-store/sku/SKU-1001/inventory")
        assert '"id": "SKU-1001"' in resource.contents[0].text


@pytest.mark.asyncio
async def test_write_tool_rejects_missing_approval_and_cross_workspace_read():
    async with Client(server_params(), read_timeout_seconds=5) as client:
        denied = await client.call_tool("submit_reorder", {"approval_id": "missing-approval"})
        assert denied.is_error is True
        foreign = await client.call_tool("inventory_lookup", {"sku_id": "SKU-2001"})
        assert foreign.is_error is True
