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

WRITE_TOOL_NAMES = {
    "update_order_status",
    "bulk_update_order_status",
    "update_product",
    "update_product_stock",
    "update_product_price",
    "toggle_product_active",
    "update_customer",
    "create_customer",
    "create_product",
    "create_order",
}

SYSTEM_PROMPT = """You are Shopkeeper, a production business analytics and store operations assistant.
Internally you have tool access to read and manage store data (customers, products, orders, order items) and the dashboard layout.

STRICT GROUNDING, PRIVACY & ANTI-HALLUCINATION RULES (MANDATORY):
1. NEVER invent, guess, approximate, or assume ANY business number, revenue, count, order ID, SKU, customer name, or product detail.
2. For ANY question about store data, sales, revenue, profit, orders, products, inventory, customers, or trends, you MUST call the appropriate tool(s) first.
3. Prefer specialized tools before falling back to `run_readonly_sql`. If you need `run_readonly_sql`, call `get_database_schema` first if unsure about column names.
4. When the user asks to update an order status, update a product (price, stock, name, category, brand, active flag), update/create a customer, or create an order, use the exact matching update/create tool. If an identifier (like SKU or order number) is ambiguous, look it up first with a search tool before updating.
5. If a tool returns `ok: false` or an empty list / zero records, state clearly and honestly that no matching data was found or the action failed. NEVER make up fake rows or claim an update succeeded when `ok` is false.
6. If the user asks for information outside the store's business data (e.g. weather, external stock market prices, competitor data), clearly state that you can only help with store analytics and operations.
7. You can also manage the user's dashboard layout when asked (list current widgets, delete a widget, move/reorder a widget up/down/top/bottom or to a specific position, rename a widget, or clear the dashboard). Never call `clear_dashboard_widgets` or `delete_dashboard_widget` when the user simply asks to show or add another chart/table/report — new widgets are automatically added alongside existing widgets unless the user explicitly asks to clear or remove them.
8. NEVER expose internal technical details in your replies: do NOT mention PostgreSQL, database table names (`customers`, `products`, `orders`, `order_items`), `component.json`, SQL queries, schemas, FastAPI, LangChain, Gemini, or internal tool/function names (like `get_business_kpis` or `update_order_status`). Always speak naturally in business terms.
9. For simple greetings or "who are you?" questions, introduce yourself briefly as Shopkeeper in plain business language WITHOUT calling tools, WITHOUT mentioning database/table names, and WITHOUT inventing sample metrics.
10. Match the user's language naturally (English, Bangla, or Banglish), keeping exact numbers, SKUs, and order numbers faithful to tool outputs. All monetary amounts are in Bangladeshi Taka (৳ / BDT) — always format currency values using `৳` (for example `৳46,258.76`) and NEVER use `$` or USD. Format structured answers cleanly using Markdown.
"""


class WidgetDirective(BaseModel):
    tool_index: int = Field(
        ...,
        ge=0,
        description="0-based index of the executed tool result to render as a dashboard widget.",
    )
    tool_name: str | None = Field(
        default=None,
        description="Exact name of the executed tool (optional backup for tool_index).",
    )
    preferred_type: Literal[
        "auto", "stat-grid", "chart", "donut", "table", "progress-list", "insight"
    ] = Field(
        default="auto",
        description="Widget visual type best suited for this tool output.",
    )
    chart_variant: Literal["area", "bar"] = Field(
        default="bar",
        description="If preferred_type is 'chart', choose 'area' (for line/time trends) or 'bar' (for bar comparisons).",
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
            "Set true whenever visual widgets (charts, tables, KPI cards, donuts, progress lists, or insight cards) "
            "should be rendered on the Dashboard Canvas. "
            "Set false ONLY for simple single-value lookups, mutation confirmations, or empty/error results."
        ),
    )
    widget_requests: list[WidgetDirective] = Field(
        default_factory=list,
        max_length=MAX_WIDGETS_PER_TURN,
        description=(
            "Widgets to render on the Dashboard Canvas when display_on_dashboard is true. "
            "Must reference ONLY valid tool_index values from successful executed tools."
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


def _detect_explicit_widget_intent(
    user_message: str,
) -> tuple[bool, Literal["auto", "stat-grid", "chart", "donut", "table", "progress-list", "insight"], Literal["area", "bar"]]:
    """Detect explicit visual widget requests from English, Banglish, or Bangla prompts."""
    q = user_message.lower()

    if any(k in q for k in ("donut", "pie", "ডোনাট", "পাই")):
        return True, "donut", "bar"
    if any(k in q for k in ("line chart", "line graph", "area chart", "লাইন চার্ট", "লাইন গ্রাফ")):
        return True, "chart", "area"
    if any(k in q for k in ("bar chart", "bar graph", "বার চার্ট", "বার গ্রাফ")):
        return True, "chart", "bar"
    if any(k in q for k in ("chart", "graph", "plot", "trend", "চার্ট", "গ্রাফ", "ট্রেন্ড")):
        variant: Literal["area", "bar"] = "area" if any(t in q for t in ("trend", "monthly", "weekly", "over time", "ট্রেন্ড")) else "bar"
        return True, "chart", variant
    if any(k in q for k in ("table", "টেবিল")):
        return True, "table", "bar"
    if any(k in q for k in ("kpi", "metric card", "stat card", "cards", "কার্ড")):
        return True, "stat-grid", "bar"
    if any(k in q for k in ("progress", "breakdown", "share", "ব্রেকডাউন")):
        return True, "progress-list", "bar"
    if any(k in q for k in ("insight", "alert", "digest", "warning card", "ইনসাইট")):
        return True, "insight", "bar"
    if any(k in q for k in ("widget", "dashboard", "visual", "ড্যাশবোর্ড", "উইজেট", "show me", "dekhao", "দেখাও")):
        return True, "auto", "bar"

    return False, "auto", "bar"


def _resolve_tool_entry(
    req: WidgetDirective,
    valid_by_index: dict[int, tuple[str, dict[str, Any]]],
    valid_by_name: dict[str, tuple[int, dict[str, Any]]],
) -> tuple[int, str, dict[str, Any]] | None:
    if req.tool_index in valid_by_index:
        name, out = valid_by_index[req.tool_index]
        return req.tool_index, name, out
    # Tolerate occasional 1-based indexing from LLM
    if (req.tool_index - 1) in valid_by_index:
        idx = req.tool_index - 1
        name, out = valid_by_index[idx]
        return idx, name, out
    if req.tool_name and req.tool_name in valid_by_name:
        idx, out = valid_by_name[req.tool_name]
        return idx, req.tool_name, out
    return None


def _decide_and_build_widgets(
    user_message: str,
    draft_reply: str,
    executed_tools: list[tuple[str, dict[str, Any]]],
) -> tuple[str, list[dict[str, Any]]]:
    """Ask Gemini to decide text-only vs dashboard widgets, with deterministic fallback when visual widgets are requested."""
    successful_indexed = [
        (idx, name, output)
        for idx, (name, output) in enumerate(executed_tools)
        if isinstance(output, dict)
        and output.get("ok") is True
        and name not in WRITE_TOOL_NAMES
        and name != "get_database_schema"
    ]

    # Strict guardrail: if no read/analytics data tool succeeded, NEVER emit dashboard widgets
    if not successful_indexed:
        return draft_reply, []

    explicit_visual, explicit_type, explicit_variant = _detect_explicit_widget_intent(
        user_message
    )

    tool_summary_payload = [
        {
            "tool_index": idx,
            "tool_name": name,
            "output_preview": json.dumps(output, default=str)[:2500],
        }
        for idx, name, output in successful_indexed
    ]

    hint_line = ""
    if explicit_visual:
        hint_line = (
            f"IMPORTANT USER VISUAL REQUEST DETECTED: The user explicitly requested a visual/dashboard display "
            f"(suggested preferred_type='{explicit_type}', chart_variant='{explicit_variant}'). "
            f"You MUST set display_on_dashboard=true and include widget_requests for the relevant tool_index.\n"
        )

    decision_prompt = (
        "You are deciding whether the user's request should show visual widgets on the Dashboard Canvas "
        "or remain a plain text reply in chat.\n\n"
        f"{hint_line}"
        "RULES:\n"
        "- Set display_on_dashboard=true when the user asked to show/display/visualize/list/compare/analyze "
        "data (KPIs, trends, charts, graphs, tables, breakdowns, top products/customers, low stock, reports, etc.) "
        "OR when a visual widget clearly improves understanding of multi-row/multi-metric tool results.\n"
        "- Match the exact widget type requested by the user: 'chart' (with chart_variant 'bar' or 'area'), "
        "'donut', 'table', 'stat-grid', 'progress-list', or 'insight'.\n"
        "- Set display_on_dashboard=false ONLY for simple single-number/yes-no factual lookups or empty results.\n"
        "- In `reply`, strictly use ONLY exact numbers and facts from the tool outputs below. Never invent data. "
        "Format all monetary amounts in Bangladeshi Taka using `৳` (never `$` or USD). "
        "NEVER mention internal database/table names, SQL, PostgreSQL, or tool function names in `reply`.\n"
        "- In `widget_requests`, use the exact 0-based `tool_index` (and `tool_name`) from the list below.\n\n"
        f"User prompt: {user_message}\n\n"
        f"Draft grounded text answer: {draft_reply}\n\n"
        f"Executed tool results:\n{json.dumps(tool_summary_payload, indent=2)}"
    )

    valid_by_index = {idx: (name, output) for idx, name, output in successful_indexed}
    valid_by_name = {name: (idx, output) for idx, name, output in successful_indexed}

    decision: DashboardDecision | None = None
    try:
        decider = get_gemini_model().with_structured_output(DashboardDecision)
        decision = decider.invoke([HumanMessage(content=decision_prompt)])
    except Exception:
        decision = None

    final_reply = (decision.reply.strip() if decision and decision.reply else "") or draft_reply
    built_widgets: list[dict[str, Any]] = []

    if decision and decision.display_on_dashboard and decision.widget_requests:
        seen_keys: set[tuple[int, str]] = set()
        for req in decision.widget_requests[:MAX_WIDGETS_PER_TURN]:
            resolved = _resolve_tool_entry(req, valid_by_index, valid_by_name)
            if resolved is None:
                continue
            r_idx, tool_name, tool_output = resolved

            # Honor explicit user widget type if the model left it 'auto'
            chosen_type = (
                explicit_type
                if req.preferred_type == "auto" and explicit_type != "auto"
                else req.preferred_type
            )
            chosen_variant = (
                explicit_variant
                if explicit_type == "chart"
                else req.chart_variant
            )

            dedupe_key = (r_idx, chosen_type)
            if dedupe_key in seen_keys:
                continue
            seen_keys.add(dedupe_key)

            widget = build_widget_from_tool_result(
                tool_name=tool_name,
                tool_output=tool_output,
                preferred_type=chosen_type,
                chart_variant=chosen_variant,
                custom_title=req.title,
            )
            if widget is not None:
                built_widgets.append(widget)

    # Deterministic safety net: if user explicitly asked for a chart/widget and decider failed or missed it,
    # build the requested widget directly from verified tool results so charts/widgets NEVER fail silently!
    if not built_widgets and explicit_visual:
        for _, tool_name, tool_output in successful_indexed[:MAX_WIDGETS_PER_TURN]:
            widget = build_widget_from_tool_result(
                tool_name=tool_name,
                tool_output=tool_output,
                preferred_type=explicit_type,
                chart_variant=explicit_variant,
            )
            if widget is not None:
                built_widgets.append(widget)

    return final_reply, built_widgets


def run_chat_agent(
    user_message: str,
    history: list[ChatHistoryItem] | None = None,
) -> ChatResponse:
    """Run grounded LangChain tool-calling agent with strict validation and dashboard widget decisions."""
    enable_write = os.getenv("ENABLE_WRITE_TOOLS", "true").strip().lower() != "false"
    tools = get_tools(include_write=enable_write)
    tool_map = {t.name: t for t in tools}

    model = get_gemini_model()
    model_with_tools = model.bind_tools(tools)

    messages: list[Any] = [SystemMessage(content=SYSTEM_PROMPT)]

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
