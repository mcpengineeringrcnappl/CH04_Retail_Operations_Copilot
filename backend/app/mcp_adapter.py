import json
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters
from mcp.shared.exceptions import MCPError
from pydantic import ValidationError

from .domain import CAPABILITY_NAMES, PROTOCOL_VERSION, SIDE_EFFECT_CAPABILITIES
from .models import AppError
from .store import Store

READ_TOOLS = {"retail_catalogue", "inventory_lookup", "supplier_catalogue", "replenishment_recommendation"}
WRITE_TOOLS = {"submit_reorder", "stock_adjustment"}
ALL_TOOLS = READ_TOOLS | WRITE_TOOLS


class MCPAdapter:
    def __init__(self, store: Store, telemetry=None):
        self.store = store
        self.telemetry = telemetry

    @asynccontextmanager
    async def connect(self, actor: str, workspace_id: str, trace: str):
        self.store.guard(actor, workspace_id)
        params = StdioServerParameters(
            command=sys.executable,
            cwd=Path(__file__).resolve().parent.parent,
            args=["-m", "app.retail_mcp", "--actor", actor, "--workspace", workspace_id, "--trace", trace],
            env={"DATABASE_URL": self.store.dsn, "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1",
                 "LANGSMITH_TRACING": "false", "LANGCHAIN_TRACING_V2": "false"},
        )
        try:
            async with Client(params, read_timeout_seconds=5) as client:
                if client.protocol_version != PROTOCOL_VERSION:
                    raise AppError("protocol_mismatch", "Retail server negotiated an unsupported MCP protocol version.", 502)
                yield client
        except (TimeoutError, OSError, MCPError) as error:
            raise AppError("dependency_unavailable", "Retail MCP server is unavailable; inspect history before retrying.", 503, True) from error

    async def invoke(self, client, actor: str, workspace_id: str, request_id: str,
                     name: str, arguments: dict, trace: str) -> dict:
        if name not in ALL_TOOLS:
            raise AppError("permission_denied", "The host only invokes registered retail MCP tools.", 403)
        self.store.guard(actor, workspace_id, name)
        started = time.monotonic()
        outcome = "failed"
        try:
            if self.telemetry:
                with self.telemetry.tracer.start_as_current_span(f"mcp.{name}") as span:
                    span.set_attribute("mcp.tool.name", name)
                    response = await client.call_tool(name, arguments)
            else:
                response = await client.call_tool(name, arguments)
            if response.is_error:
                text = "\n".join(item.text for item in response.content if item.type == "text")
                try:
                    detail = json.loads(text)
                except json.JSONDecodeError as error:
                    raise AppError("provider_contract", "Retail tool returned an invalid error contract.", 502) from error
                raise AppError(detail.get("category", "provider_error"), detail.get("message", "Retail tool failed."),
                               int(detail.get("status", 502)), bool(detail.get("retryable", False)))
            if not isinstance(response.structured_content, dict):
                raise AppError("provider_contract", "Retail tool returned no structured result.", 502)
            outcome = "completed"
            return response.structured_content
        finally:
            duration_ms = round((time.monotonic() - started) * 1000)
            self.store.record_invocation(request_id, actor, workspace_id, name, outcome, duration_ms, PROTOCOL_VERSION, trace)
            if self.telemetry:
                self.telemetry.record_tool(name, outcome, duration_ms)

    async def catalogue(self, actor: str, workspace_id: str, trace: str) -> list[dict]:
        self.store.guard(actor, workspace_id)
        async with self.connect(actor, workspace_id, trace) as client:
            tools = (await client.list_tools()).tools
            templates = (await client.list_resource_templates()).resource_templates
            prompts = (await client.list_prompts()).prompts
            found = [{"name": item.name, "kind": "tool", "description": item.description or "",
                      "input_schema": item.input_schema, "uri": None} for item in tools]
            found += [{"name": item.name, "kind": "resource", "description": item.description or "",
                       "input_schema": {}, "uri": str(item.uri_template)} for item in templates]
            found += [{"name": item.name, "kind": "prompt", "description": item.description or "",
                       "input_schema": {arg.name: "string" for arg in item.arguments or []}, "uri": None} for item in prompts]
            enabled = self.store.capabilities(workspace_id)
            output = []
            for item in found:
                if item["name"] not in CAPABILITY_NAMES:
                    raise AppError("provider_contract", "Retail server advertised an unregistered capability.", 502)
                if enabled.get(item["name"], False):
                    output.append({**item, "id": item["name"], "side_effect": item["name"] in SIDE_EFFECT_CAPABILITIES,
                                   "owner": "Retail operations team", "protocol_version": client.protocol_version})
            if {item["name"] for item in found} != set(CAPABILITY_NAMES):
                raise AppError("provider_contract", "Retail discovery does not match the approved capability catalogue.", 502)
            return output

    async def read_resource(self, actor: str, workspace_id: str, sku_id: str, trace: str) -> dict:
        self.store.guard(actor, workspace_id, "sku_inventory")
        uri = f"retail://{workspace_id}/sku/{sku_id}/inventory"
        async with self.connect(actor, workspace_id, trace) as client:
            result = await client.read_resource(uri)
            if len(result.contents) != 1 or not hasattr(result.contents[0], "text"):
                raise AppError("provider_contract", "SKU inventory resource has an invalid representation.", 502)
            try:
                value = json.loads(result.contents[0].text)
            except json.JSONDecodeError as error:
                raise AppError("provider_contract", "SKU inventory resource returned invalid JSON.", 502) from error
            if value.get("sku", {}).get("workspace_id") != workspace_id or value.get("sku", {}).get("id") != sku_id:
                raise AppError("provider_contract", "SKU resource scope did not match the request.", 502)
            return value

    async def execute_approved(self, actor: str, workspace_id: str, request_id: str,
                               approval_id: str, action: str, trace: str) -> dict:
        tool_name = "submit_reorder" if action == "reorder" else "stock_adjustment"
        async with self.connect(actor, workspace_id, trace) as client:
            return await self.invoke(client, actor, workspace_id, request_id, tool_name,
                                     {"approval_id": approval_id}, trace)