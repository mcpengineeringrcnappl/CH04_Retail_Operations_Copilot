from typing import TypedDict

from langchain.tools import tool
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import JsonValue, ValidationError

from .domain import PROTOCOL_VERSION, as_retail_sku, get_sku
from .mcp_adapter import MCPAdapter
from .models import AppError, Recommendation


class RetailState(TypedDict):
    evidence: dict[str, dict[str, JsonValue]]
    steps: list[str]
    result: dict[str, JsonValue]


class RetailOperationsAgent:
    """Fixed LangGraph host workflow. It reads MCP context; it cannot run write tools."""

    def __init__(self, adapter: MCPAdapter):
        self.adapter = adapter

    async def run(self, actor: str, workspace_id: str, sku_id: str, request_id: str,
                  question: str, trace: str) -> Recommendation:
        async with self.adapter.connect(actor, workspace_id, trace) as client:
            category = get_sku(sku_id, workspace_id)["category"]
            await client.get_prompt("replenishment_review", {"category": category})

            @tool
            async def retail_tool(name: str, arguments: dict[str, JsonValue]) -> dict[str, JsonValue]:
                """Invoke an approved, read-only retail MCP capability."""
                return await self.adapter.invoke(client, actor, workspace_id, request_id, name, arguments, trace)

            stages = [("inventory_context", "inventory_lookup"), ("supplier_context", "supplier_catalogue"),
                      ("replenishment_rule", "replenishment_recommendation")]
            graph = StateGraph(RetailState)
            previous = START
            for stage, tool_name in stages:
                async def read_stage(state, current=stage, capability=tool_name):
                    result = await retail_tool.ainvoke({"name": capability, "arguments": {"sku_id": sku_id}})
                    return {"evidence": {**state["evidence"], capability: result},
                            "steps": [*state["steps"], current]}
                graph.add_node(stage, read_stage)
                graph.add_edge(previous, stage)
                previous = stage

            def compose(state):
                evidence = state["evidence"]
                docs = [Document(page_content=str(value), metadata={"source": value.get("source", {})}) for value in evidence.values()]
                template = ChatPromptTemplate.from_messages([
                    ("system", "Use synthetic retail evidence only. Distinguish inventory facts from proposed actions. Never execute an order."),
                    ("human", "Prepare a bounded replenishment review for SKU {sku_id}. Note: {question}"),
                ])
                formatted = template.invoke({"sku_id": sku_id, "question": question})
                if len(formatted.to_messages()) != 2 or len(docs) != 3:
                    raise AppError("provider_contract", "Retail evidence context is incomplete.", 502)
                parts = evidence["replenishment_recommendation"]
                sources = []
                for value in evidence.values():
                    source = value.get("source")
                    if isinstance(source, dict) and source not in sources:
                        sources.append(source)
                result = {
                    "sku": as_retail_sku(sku_id, workspace_id, self.adapter.store).model_dump(mode="json"),
                    "supplier": parts["supplier"], "priority": parts["priority"],
                    "suggested_reorder_units": parts["suggested_reorder_units"], "rationale": parts["rationale"],
                    "sources": sources, "workflow_steps": [*state["steps"], "compose_replenishment_review"],
                    "protocol_version": PROTOCOL_VERSION, "template_version": "1.0",
                    "limitations": "Synthetic retail fixtures. The result is a review cue, not a purchase order; all supplier contact and stock changes require an approved local action.",
                }
                try:
                    validated = Recommendation.model_validate(result)
                except ValidationError as error:
                    raise AppError("provider_contract", "Retail outputs failed the recommendation contract.", 502) from error
                return {"result": validated.model_dump(mode="json")}

            graph.add_node("compose_review", compose)
            graph.add_edge(previous, "compose_review")
            graph.add_edge("compose_review", END)
            with tracing_context(enabled=False):
                output = await graph.compile().ainvoke({"evidence": {}, "steps": [], "result": {}}, config={"recursion_limit": 8})
            return Recommendation.model_validate(output["result"])