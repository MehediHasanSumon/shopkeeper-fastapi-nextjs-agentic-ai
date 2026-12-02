from __future__ import annotations

import json
import os
from typing import Any, Literal

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from pydantic import BaseModel, Field

from .component_store import append_widgets, load_widgets
from .model import get_gemini_model
from .schemas import ChatHistoryItem, ChatResponse
from .tools import get_tools
from .widget_builder import build_widget_from_tool_result

MAX_TOOL_STEPS = 5
MAX_WIDGETS_PER_TURN = 4
DASHBOARD_TOOL_NAMES = {
    "list_dashboard_widgets",
    "delete_dashboard_widget",
    "move_dashboard_widget",
    "rename_dashboard_widget",
    "clear_dashboard_widgets",
}

SYSTEM_PROMPT = """You are Shopkeeper, a production business analytics assistant for an e-commerce store.
Internally you have read access to store data across customers, products, orders, and order line items via tools.

STRICT GROUNDING, PRIVACY & ANTI-HALLUCINATION RULES (MANDATORY):
1. NEVER invent, guess, approximate, or assume ANY business number, revenue, count, order ID, SKU, customer name, or product detail.
2. For ANY question about store data, sales, revenue, profit, orders, products, inventory, customers, or trends, you MUST call the appropriate tool(s) first.
3. Prefer specialized tools before falling back to `run_readonly_sql`. If you need `run_readonly_sql`, call `get_database_schema` first if unsure about column names.
4. If a tool returns `ok: false` or an empty list / zero records, state clearly and honestly that no matching data was found. NEVER make up fake rows or numbers.
5. If the user asks for information outside the store's business data (e.g. weather, external stock market prices, competitor data), clearly state that you can only help with store analytics and reporting.
6. If the user asks to modify/update/create records and write tools are not available, clearly inform them that editing records is currently disabled.
7. You can also manage the user's dashboard layout when asked (list current widgets, delete a widget, move/reorder a widget up/down/top/bottom or to a specific position, rename a widget, or clear the dashboard). If unsure which widgets are currently on the dashboard, call `list_dashboard_widgets` first before deleting, moving, or renaming. Never call `clear_dashboard_widgets` or `delete_dashboard_widget` when the user simply asks to show or add another chart/table/report — new widgets are automatically added alongside existing widgets unless the user explicitly asks to clear or remove them.
8. NEVER expose internal technical details in your replies: do NOT mention PostgreSQL, database table names (`customers`, `products`, `orders`, `order_items`), `component.json`, SQL queries, schemas, FastAPI, LangChain, Gemini, or internal tool/function names (like `get_business_kpis` or `delete_dashboard_widget`). Always speak naturally in business terms (e.g., "your store's sales, orders, inventory, and customer data" or "your dashboard").
9. For simple greetings or "who are you?" questions, introduce yourself briefly as Shopkeeper in plain business language WITHOUT calling tools, WITHOUT mentioning database/table names, and WITHOUT inventing sample metrics.
10. Match the user's language naturally (English, Bangla, or Banglish), keeping exact numbers, SKUs, and order numbers faithful to tool outputs. All monetary amounts are in Bangladeshi Taka (৳ / BDT) — always format currency values using `৳` (for example `৳46,258.76`) and NEVER use `$` or USD. Format structured answers cleanly using Markdown.
"""


class WidgetDirective(BaseModel):
    tool_index: int = Field(
        ...,
        ge=0,
        description="0-based index of the executed tool result to render as a dashboard widget.",
    )
    preferred_type: Literal[
        "auto", "stat-grid", "chart", "donut", "table", "progress-list", "insight"
    ] = Field(
        default="auto",
        description="Widget visual type best suited for this tool output.",
    )
    chart_variant: Literal["area", "bar"] = Field(
        default="bar",
        description="If preferred_type is 'chart', choose 'area' (for time trends) or 'bar' (for category/brand comparisons).",
    )
    title: str | None = Field(
        default=None,
        max_length=100,
        description="Optional concise title for the widget.",
    )


class DashboardDecision(BaseModel):
    reply: str = Field(
        ...,
        min_length=1,
        description=(
            "Concise, accurate final answer to show in the chat panel. "
            "Must cite ONLY facts and exact numbers present in the executed tool outputs."
        ),
    )
    display_on_dashboard: bool = Field(
        ...,
        description=(
            "Set true if visual widgets (charts, tables, KPI cards, donuts, progress lists, or alerts) "
            "should be rendered on the Dashboard Canvas. "
            "Set false if a plain text reply in chat is more appropriate (e.g., simple single-value lookup, "
            "short factual confirmation, or empty/error result)."
        ),
    )
    widget_requests: list[WidgetDirective] = Field(
        default_factory=list,
        max_length=MAX_WIDGETS_PER_TURN,
        description=(
            "Widgets to render on the Dashboard Canvas when display_on_dashboard is true. "
            "Must reference ONLY valid tool_index values from successful executed tools. Leave empty if display_on_dashboard is false."
        ),
    )


def _extract_text(message: AIMessage) -> str:
    if hasattr(message, "text") and message.text:
        return str(message.text).strip()
    content = message.content
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        return "\n".join(p for p in parts if p).strip()
    return str(content).strip()


def _decide_and_build_widgets(
    user_message: str,
    draft_reply: str,
    executed_tools: list[tuple[str, dict[str, Any]]],
) -> tuple[str, list[dict[str, Any]]]:
    """Ask Gemini to decide text-only vs dashboard widgets, then deterministically build & validate widgets."""
    successful_indexed = [
        (idx, name, output)
        for idx, (name, output) in enumerate(executed_tools)
        if isinstance(output, dict) and output.get("ok") is True
    ]

    # Strict guardrail: if no tool succeeded, NEVER emit dashboard widgets
    if not successful_indexed:
        return draft_reply, []

    tool_summary_payload = [
        {
            "tool_index": idx,
            "tool_name": name,
            "output_preview": json.dumps(output, default=str)[:2500],
        }
        for idx, name, output in successful_indexed
    ]

    decision_prompt = (
        "You are deciding whether the user's request should show visual widgets on the Dashboard Canvas "
        "or remain a plain text reply in chat.\n\n"
        "RULES:\n"
        "- Set display_on_dashboard=true when the user asked to show/display/visualize/list/compare/analyze "
        "data (KPIs, trends, charts, graphs, tables, breakdowns, top products/customers, low stock, reports, etc.) "
        "OR when a visual widget clearly improves understanding of multi-row/multi-metric tool results.\n"
        "- Set display_on_dashboard=false when the user asked a very simple single-number/yes-no question "
        "that needs only a brief text sentence, OR when the tool returned empty data.\n"
        "- In `reply`, strictly use ONLY exact numbers and facts from the tool outputs below. Never invent data. "
        "Format all monetary amounts in Bangladeshi Taka using `৳` (never `$` or USD). "
        "NEVER mention internal database/table names, SQL, PostgreSQL, or tool function names in `reply`.\n"
        "- In `widget_requests`, ONLY reference `tool_index` values present in the list below.\n\n"
        f"User prompt: {user_message}\n\n"
        f"Draft grounded text answer: {draft_reply}\n\n"
        f"Executed tool results:\n{json.dumps(tool_summary_payload, indent=2)}"
    )

    try:
        decider = get_gemini_model().with_structured_output(DashboardDecision)
        decision = decider.invoke([HumanMessage(content=decision_prompt)])
    except Exception:
        return draft_reply, []

    final_reply = decision.reply.strip() or draft_reply

    if not decision.display_on_dashboard or not decision.widget_requests:
        return final_reply, []

    valid_map = {idx: (name, output) for idx, name, output in successful_indexed}
    built_widgets: list[dict[str, Any]] = []
    seen_keys: set[tuple[int, str]] = set()

    for req in decision.widget_requests[:MAX_WIDGETS_PER_TURN]:
        if req.tool_index not in valid_map:
            continue
        dedupe_key = (req.tool_index, req.preferred_type)
        if dedupe_key in seen_keys:
            continue
        seen_keys.add(dedupe_key)

        tool_name, tool_output = valid_map[req.tool_index]
        widget = build_widget_from_tool_result(
            tool_name=tool_name,
            tool_output=tool_output,
            preferred_type=req.preferred_type,
            chart_variant=req.chart_variant,
            custom_title=req.title,
        )
        if widget is not None:
            built_widgets.append(widget)

    return final_reply, built_widgets


def run_chat_agent(
    user_message: str,
    history: list[ChatHistoryItem] | None = None,
) -> ChatResponse:
    """Run grounded LangChain tool-calling agent with strict validation and dashboard widget decisions."""
    enable_write = os.getenv("ENABLE_WRITE_TOOLS", "false").strip().lower() == "true"
    tools = get_tools(include_write=enable_write)
    tool_map = {t.name: t for t in tools}

    model = get_gemini_model()
    model_with_tools = model.bind_tools(tools)

    messages: list[Any] = [SystemMessage(content=SYSTEM_PROMPT)]

    # Include up to last 6 conversation turns for natural follow-ups
    if history:
        for item in history[-6:]:
            if item.role == "user":
                messages.append(HumanMessage(content=item.content))
            else:
                messages.append(AIMessage(content=item.content))

    messages.append(HumanMessage(content=user_message))

    executed_tools: list[tuple[str, dict[str, Any]]] = []
    final_ai_message: AIMessage | None = None

    for _ in range(MAX_TOOL_STEPS):
        ai_msg = model_with_tools.invoke(messages)
        messages.append(ai_msg)
        final_ai_message = ai_msg

        tool_calls = getattr(ai_msg, "tool_calls", None) or []
        if not tool_calls:
            break

        for tc in tool_calls:
            tc_name = str(tc.get("name", ""))
            tc_args = tc.get("args") or {}
            tc_id = str(tc.get("id") or f"call-{len(executed_tools)}")

            if tc_name not in tool_map:
                result: dict[str, Any] = {
                    "ok": False,
                    "error": f"Tool '{tc_name}' is not registered or not allowed.",
                }
            else:
                try:
                    raw_out = tool_map[tc_name].invoke(tc_args)
                    result = (
                        raw_out
                        if isinstance(raw_out, dict)
                        else {"ok": True, "result": raw_out}
                    )
                except Exception as exc:
                    result = {"ok": False, "error": f"Tool execution error: {exc}"}

            executed_tools.append((tc_name, result))
            messages.append(
                ToolMessage(
                    content=json.dumps(result, default=str),
                    tool_call_id=tc_id,
                    name=tc_name,
                )
            )
    else:
        # Step cap reached after tool calls: ask model for a final grounded summary without more tool calls
        messages.append(
            HumanMessage(
                content="Provide your concise final answer using only the tool results already collected."
            )
        )
        final_ai_message = model.invoke(messages)

    draft_reply = (
        _extract_text(final_ai_message)
        if final_ai_message is not None
        else "I could not generate a response."
    )

    tools_used = list(dict.fromkeys(name for name, _ in executed_tools))

    if not executed_tools:
        return ChatResponse(
            content=draft_reply or "I'm ready to help with your store analytics.",
            widgets=[],
            dashboard_updated=False,
            tools_used=[],
            mode="text",
        )

    dashboard_mutated = any(
        isinstance(out, dict) and out.get("ok") is True and out.get("dashboard_mutated") is True
        for _, out in executed_tools
    )
    data_executed_tools = [
        (name, out) for name, out in executed_tools if name not in DASHBOARD_TOOL_NAMES
    ]

    if not data_executed_tools:
        persisted = load_widgets() if dashboard_mutated else []
        return ChatResponse(
            content=draft_reply,
            widgets=persisted,
            dashboard_updated=dashboard_mutated,
            tools_used=tools_used,
            mode="widgets" if dashboard_mutated else "text",
        )

    final_reply, newly_built_widgets = _decide_and_build_widgets(
        user_message=user_message,
        draft_reply=draft_reply,
        executed_tools=data_executed_tools,
    )

    if newly_built_widgets:
        persisted = append_widgets(newly_built_widgets)
        return ChatResponse(
            content=final_reply,
            widgets=persisted,
            dashboard_updated=True,
            tools_used=tools_used,
            mode="widgets",
        )

    if dashboard_mutated:
        persisted = load_widgets()
        return ChatResponse(
            content=final_reply,
            widgets=persisted,
            dashboard_updated=True,
            tools_used=tools_used,
            mode="widgets",
        )

    return ChatResponse(
        content=final_reply,
        widgets=[],
        dashboard_updated=False,
        tools_used=tools_used,
        mode="text",
    )
