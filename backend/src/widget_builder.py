from __future__ import annotations

import uuid
from typing import Any, Literal

from .widget_schemas import validate_widget_spec

PALETTE = [
    "#0d9488",
    "#0284c7",
    "#f59e0b",
    "#64748b",
    "#10b981",
    "#6366f1",
    "#e11d48",
    "#14b8a6",
]

CURRENCY_KEY_HINTS = (
    "revenue",
    "price",
    "cost",
    "amount",
    "spend",
    "profit",
    "subtotal",
    "discount",
    "value",
    "ltv",
    "capital",
    "volume",
    "aov",
    "cogs",
)

LABEL_KEY_PRIORITY = (
    "period",
    "month",
    "category",
    "brand",
    "region",
    "status",
    "segment",
    "payment_method",
    "full_name",
    "customer_name",
    "name",
    "product_name",
    "sku",
    "order_number",
)

METRIC_KEY_PRIORITY = (
    "revenue",
    "net_profit",
    "total_spend",
    "total_amount",
    "total_volume",
    "lost_value",
    "lost_revenue",
    "tied_up_capital",
    "estimated_reorder_cost",
    "units_sold",
    "recommended_reorder_qty",
    "orders",
    "order_count",
    "count",
    "stock_qty",
    "current_stock",
    "price",
    "customers",
)


def _uid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:6]}"


def _is_currency_key(key: str) -> bool:
    kl = key.lower()
    if "count" in kl or "pct" in kl or "rate" in kl or "qty" in kl or "days" in kl:
        return False
    return any(h in kl for h in CURRENCY_KEY_HINTS)


def _fmt_currency(val: float | int) -> str:
    v = float(val)
    if abs(v) >= 1_000_000:
        return f"৳{v / 1_000_000:.2f}M"
    if abs(v) >= 1_000:
        return f"৳{v:,.2f}" if v % 1 else f"৳{v:,.0f}"
    return f"৳{v:,.2f}"


def _extract_rows_from_tool_output(tool_output: dict[str, Any]) -> list[dict[str, Any]]:
    for key in (
        "rows",
        "series",
        "monthly",
        "categories",
        "brands",
        "regions",
        "methods",
        "segments",
        "breakdown",
        "orders",
        "products",
        "customers",
        "recommendations",
        "by_status",
        "top_affected_categories",
    ):
        val = tool_output.get(key)
        if isinstance(val, list) and val and isinstance(val[0], dict):
            return val
    order = tool_output.get("order")
    if isinstance(order, dict) and isinstance(order.get("items"), list) and order["items"]:
        return order["items"]
    return []


def _pick_label_and_metric_keys(
    rows: list[dict[str, Any]],
) -> tuple[str | None, str | None, str | None]:
    if not rows:
        return None, None, None
    sample = rows[0]
    keys = [k for k in sample.keys() if k != "id"]

    label_key = None
    for candidate in LABEL_KEY_PRIORITY:
        if candidate in sample and isinstance(sample[candidate], str):
            label_key = candidate
            break
    if label_key is None:
        for k in keys:
            if isinstance(sample[k], str):
                label_key = k
                break

    numeric_keys = [
        k
        for k in keys
        if k != label_key
        and not isinstance(sample[k], bool)
        and isinstance(sample[k], (int, float))
        and not k.endswith("_id")
    ]

    primary_key = None
    for candidate in METRIC_KEY_PRIORITY:
        if candidate in numeric_keys:
            primary_key = candidate
            break
    if primary_key is None and numeric_keys:
        primary_key = numeric_keys[0]

    secondary_key = None
    if primary_key == "revenue" and "net_profit" in numeric_keys:
        secondary_key = "net_profit"
    elif primary_key == "revenue" and "cogs" in numeric_keys:
        secondary_key = "cogs"

    return label_key, primary_key, secondary_key


def _build_generic_table(
    rows: list[dict[str, Any]],
    title: str,
    subtitle: str,
    columns: list[dict[str, Any]] | None = None,
    status_filter_key: str | None = None,
) -> dict[str, Any] | None:
    if not rows:
        return None

    clean_rows: list[dict[str, str | int | float]] = []
    for idx, r in enumerate(rows[:50]):
        clean: dict[str, str | int | float] = {"id": str(r.get("id", f"r-{idx + 1}"))}
        for k, v in r.items():
            if v is None:
                clean[k] = "—"
            elif isinstance(v, bool):
                clean[k] = "Active" if v else "Inactive"
            elif isinstance(v, (str, int, float)):
                clean[k] = v
            else:
                clean[k] = str(v)
        clean_rows.append(clean)

    if columns is None:
        sample_keys = [k for k in rows[0].keys() if k != "id"][:8]
        columns = []
        for k in sample_keys:
            kl = k.lower()
            fmt = "text"
            align = "left"
            if _is_currency_key(kl):
                fmt = "currency"
                align = "right"
            elif any(w in kl for w in ("count", "qty", "stock", "units", "orders", "customers")):
                fmt = "number"
                align = "right"
            elif any(w in kl for w in ("sku", "order_number", "session")):
                fmt = "mono"
            elif kl in ("status", "segment", "is_active"):
                fmt = "badge"
            columns.append(
                {
                    "key": k,
                    "label": k.replace("_", " ").title(),
                    "format": fmt,
                    "align": align,
                }
            )

    return validate_widget_spec(
        {
            "id": _uid("tbl"),
            "type": "table",
            "title": title,
            "subtitle": subtitle,
            "searchable": True,
            "statusFilterKey": status_filter_key,
            "columns": columns,
            "rows": clean_rows,
        }
    )


def _build_generic_chart(
    rows: list[dict[str, Any]],
    title: str,
    subtitle: str,
    variant: Literal["area", "bar"] = "bar",
) -> dict[str, Any] | None:
    label_key, primary_key, secondary_key = _pick_label_and_metric_keys(rows)
    if not label_key or not primary_key:
        return None

    is_curr = _is_currency_key(primary_key)
    primary_label = f"{primary_key.replace('_', ' ').title()}{' (৳)' if is_curr else ''}"
    secondary_label = (
        f"{secondary_key.replace('_', ' ').title()}{' (৳)' if _is_currency_key(secondary_key) else ''}"
        if secondary_key
        else None
    )

    points = []
    for r in rows[:15]:
        raw_label = str(r.get(label_key, "Item"))
        short_label = raw_label[:16] + ("…" if len(raw_label) > 16 else "")
        pt: dict[str, Any] = {
            "label": short_label,
            "primary": round(float(r.get(primary_key) or 0), 2),
        }
        if secondary_key:
            pt["secondary"] = round(float(r.get(secondary_key) or 0), 2)
        points.append(pt)

    if not points:
        return None

    return validate_widget_spec(
        {
            "id": _uid("chart"),
            "type": "chart",
            "title": title,
            "subtitle": subtitle,
            "variant": variant,
            "allowVariantSwitch": True,
            "primaryLabel": primary_label,
            "secondaryLabel": secondary_label,
            "valuePrefix": "৳" if is_curr else "",
            "data": points,
        }
    )


def _build_generic_donut(
    rows: list[dict[str, Any]],
    title: str,
    subtitle: str,
) -> dict[str, Any] | None:
    label_key, primary_key, _ = _pick_label_and_metric_keys(rows)
    if not label_key or not primary_key:
        return None

    is_curr = _is_currency_key(primary_key)
    top_rows = rows[:8]
    slices = []
    total = 0.0
    for idx, r in enumerate(top_rows):
        val = max(0.0, round(float(r.get(primary_key) or 0), 2))
        total += val
        slices.append(
            {
                "id": f"sl-{idx}",
                "label": str(r.get(label_key, f"Item {idx + 1}"))[:40],
                "value": val,
                "color": PALETTE[idx % len(PALETTE)],
            }
        )

    if not slices or total <= 0:
        return None

    center_value = _fmt_currency(total) if is_curr else f"{int(round(total)):,}"
    center_label = primary_key.replace("_", " ").title()

    return validate_widget_spec(
        {
            "id": _uid("donut"),
            "type": "donut",
            "title": title,
            "subtitle": subtitle,
            "centerLabel": center_label[:40],
            "centerValue": center_value,
            "slices": slices,
        }
    )


def _build_generic_progress_list(
    rows: list[dict[str, Any]],
    title: str,
    subtitle: str,
) -> dict[str, Any] | None:
    label_key, primary_key, _ = _pick_label_and_metric_keys(rows)
    if not label_key or not primary_key:
        return None

    is_curr = _is_currency_key(primary_key)
    top_rows = rows[:10]
    max_val = max((float(r.get(primary_key) or 0) for r in top_rows), default=1.0) or 1.0

    items = []
    for idx, r in enumerate(top_rows):
        val = max(0.0, round(float(r.get(primary_key) or 0), 2))
        items.append(
            {
                "id": f"pr-{idx}",
                "label": str(r.get(label_key, f"Item {idx + 1}"))[:70],
                "value": val,
                "maxValue": max_val,
                "displayValue": _fmt_currency(val) if is_curr else f"{int(round(val)):,}",
                "color": PALETTE[idx % len(PALETTE)],
            }
        )

    if not items:
        return None

    return validate_widget_spec(
        {
            "id": _uid("prog"),
            "type": "progress-list",
            "title": title,
            "subtitle": subtitle,
            "items": items,
        }
    )


def _build_generic_insight(
    tool_name: str,
    tool_output: dict[str, Any],
    title: str,
) -> dict[str, Any] | None:
    rows = _extract_rows_from_tool_output(tool_output)
    highlights: list[str] = []
    if rows:
        label_key, primary_key, _ = _pick_label_and_metric_keys(rows)
        if label_key and primary_key:
            is_curr = _is_currency_key(primary_key)
            for r in rows[:4]:
                val = r.get(primary_key, 0)
                val_str = _fmt_currency(val) if is_curr else str(val)
                highlights.append(f"{r.get(label_key)}: {val_str}")

    if not highlights:
        for k, v in tool_output.items():
            if k in ("ok", "period", "days", "count") or isinstance(v, (dict, list)):
                continue
            val_str = _fmt_currency(v) if isinstance(v, (int, float)) and _is_currency_key(k) else str(v)
            highlights.append(f"{k.replace('_', ' ').title()}: {val_str}")
            if len(highlights) >= 4:
                break

    if not highlights:
        return None

    return validate_widget_spec(
        {
            "id": _uid("ins"),
            "type": "insight",
            "title": title,
            "badge": "Store Summary",
            "tone": "info",
            "summary": f"Key highlights from {tool_name.replace('_', ' ')}.",
            "highlights": highlights,
        }
    )


def build_widget_from_tool_result(
    tool_name: str,
    tool_output: dict[str, Any],
    preferred_type: Literal["auto", "stat-grid", "chart", "donut", "table", "progress-list", "insight"] = "auto",
    chart_variant: Literal["area", "bar"] = "bar",
    custom_title: str | None = None,
) -> dict[str, Any] | None:
    """Deterministically build a strictly validated WidgetSpec directly from verified tool output.

    Supports flexible rendering into chart (area/bar), donut, progress-list, table, stat-grid,
    or insight card while guaranteeing 100% real database numbers.
    """
    if not isinstance(tool_output, dict) or not tool_output.get("ok"):
        return None

    default_title = custom_title or tool_name.replace("_", " ").replace("get ", "").title()

    # 1. Business KPIs -> stat-grid
    if tool_name == "get_business_kpis":
        kpis = tool_output.get("kpis") or {}
        if not kpis:
            return None
        items = [
            {
                "id": "kpi-rev",
                "label": "Total Revenue",
                "value": _fmt_currency(kpis.get("total_revenue", 0)),
                "change": f"{kpis.get('fulfilled_orders', 0)} fulfilled",
                "trend": "up",
                "comparison": str(tool_output.get("period", "all_time")).replace("_", " "),
                "icon": "dollar",
            },
            {
                "id": "kpi-orders",
                "label": "Total Orders",
                "value": f"{int(kpis.get('total_orders', 0)):,}",
                "change": f"{kpis.get('pending_orders', 0)} pending",
                "trend": "neutral",
                "comparison": f"AOV {_fmt_currency(kpis.get('average_order_value', 0))}",
                "icon": "activity",
            },
            {
                "id": "kpi-customers",
                "label": "Customers",
                "value": f"{int(kpis.get('total_customers', 0)):,}",
                "change": "Registered",
                "trend": "neutral",
                "icon": "users",
            },
            {
                "id": "kpi-products",
                "label": "Active Products",
                "value": f"{int(kpis.get('active_products', 0)):,}",
                "change": f"{kpis.get('low_stock_products', 0)} low stock",
                "trend": "down" if int(kpis.get("low_stock_products", 0)) > 0 else "up",
                "comparison": f"of {kpis.get('total_products', 0)} total",
                "icon": "check",
            },
        ]
        return validate_widget_spec(
            {
                "id": _uid("kpi"),
                "type": "stat-grid",
                "title": custom_title or "Business KPIs",
                "subtitle": "Store performance overview",
                "columns": 4,
                "items": items,
            }
        )

    # 2. Period Comparison -> stat-grid
    if tool_name == "compare_periods":
        curr = tool_output.get("current_period") or {}
        chg = tool_output.get("change_pct") or {}
        w_days = tool_output.get("window_days", 30)

        def fmt_pct(v: float | None) -> tuple[str, Literal["up", "down", "neutral"]]:
            if v is None:
                return "N/A", "neutral"
            sign = "+" if v >= 0 else ""
            return f"{sign}{v}%", ("up" if v >= 0 else "down")

        rev_chg, rev_t = fmt_pct(chg.get("revenue_pct"))
        ord_chg, ord_t = fmt_pct(chg.get("orders_pct"))
        aov_chg, aov_t = fmt_pct(chg.get("aov_pct"))

        return validate_widget_spec(
            {
                "id": _uid("cmp"),
                "type": "stat-grid",
                "title": custom_title or f"Last {w_days} Days vs Previous {w_days} Days",
                "columns": 3,
                "items": [
                    {
                        "id": "cmp-rev",
                        "label": f"Revenue ({w_days}d)",
                        "value": _fmt_currency(curr.get("revenue", 0)),
                        "change": rev_chg,
                        "trend": rev_t,
                        "comparison": f"vs prior {w_days}d",
                        "icon": "dollar",
                    },
                    {
                        "id": "cmp-ord",
                        "label": f"Orders ({w_days}d)",
                        "value": str(curr.get("orders", 0)),
                        "change": ord_chg,
                        "trend": ord_t,
                        "comparison": f"vs prior {w_days}d",
                        "icon": "activity",
                    },
                    {
                        "id": "cmp-aov",
                        "label": "Avg Order Value",
                        "value": _fmt_currency(curr.get("aov", 0)),
                        "change": aov_chg,
                        "trend": aov_t,
                        "comparison": f"vs prior {w_days}d",
                        "icon": "trending",
                    },
                ],
            }
        )

    # 3. Revenue Trend -> chart (area/bar), table, or progress-list
    if tool_name == "get_revenue_trend":
        series = tool_output.get("series") or []
        if not series:
            return None
        if preferred_type == "table":
            return _build_generic_table(
                series,
                title=custom_title or "Revenue Trend",
                subtitle=f"Grouped by {tool_output.get('granularity', 'month')}",
            )
        if preferred_type == "progress-list":
            return _build_generic_progress_list(
                series,
                title=custom_title or "Revenue by Period",
                subtitle=f"Grouped by {tool_output.get('granularity', 'month')}",
            )
        variant = "area" if preferred_type == "auto" else chart_variant
        return validate_widget_spec(
            {
                "id": _uid("rev-chart"),
                "type": "chart",
                "title": custom_title or "Revenue Trend",
                "subtitle": f"Grouped by {tool_output.get('granularity', 'month')}",
                "variant": variant,
                "allowVariantSwitch": True,
                "primaryLabel": "Revenue (৳)",
                "valuePrefix": "৳",
                "data": [
                    {"label": str(pt["period"]), "primary": float(pt["revenue"])}
                    for pt in series
                ],
            }
        )

    # 4. Profit Summary -> chart, stat-grid, or table
    if tool_name == "get_profit_summary":
        monthly = tool_output.get("monthly") or []
        summary = tool_output.get("summary") or {}
        if monthly and preferred_type == "table":
            return _build_generic_table(
                monthly,
                title=custom_title or "Monthly Profitability",
                subtitle=f"Overall Margin: {summary.get('margin_pct', 0)}%",
            )
        if monthly and preferred_type in ("auto", "chart"):
            return validate_widget_spec(
                {
                    "id": _uid("profit-chart"),
                    "type": "chart",
                    "title": custom_title or "Revenue vs Net Profit",
                    "subtitle": f"Overall Margin: {summary.get('margin_pct', 0)}% · Net Profit: {_fmt_currency(summary.get('net_profit', 0))}",
                    "variant": chart_variant,
                    "allowVariantSwitch": True,
                    "primaryLabel": "Gross Revenue (৳)",
                    "secondaryLabel": "Net Profit (৳)",
                    "valuePrefix": "৳",
                    "data": [
                        {
                            "label": str(m["month"]),
                            "primary": float(m["revenue"]),
                            "secondary": float(m["net_profit"]),
                        }
                        for m in monthly
                    ],
                }
            )
        if summary:
            return validate_widget_spec(
                {
                    "id": _uid("profit-kpi"),
                    "type": "stat-grid",
                    "title": custom_title or "Profitability Summary",
                    "columns": 3,
                    "items": [
                        {
                            "id": "p-rev",
                            "label": "Gross Revenue",
                            "value": _fmt_currency(summary.get("gross_revenue", 0)),
                            "change": "fulfilled",
                            "trend": "up",
                            "icon": "dollar",
                        },
                        {
                            "id": "p-cogs",
                            "label": "Total COGS",
                            "value": _fmt_currency(summary.get("total_cogs", 0)),
                            "change": "product cost",
                            "trend": "neutral",
                            "icon": "activity",
                        },
                        {
                            "id": "p-net",
                            "label": "Net Profit",
                            "value": _fmt_currency(summary.get("net_profit", 0)),
                            "change": f"{summary.get('margin_pct', 0)}% margin",
                            "trend": "up",
                            "icon": "trending",
                        },
                    ],
                }
            )
        return None

    # 5. Sales by Category -> chart, donut, progress-list, or table
    if tool_name == "get_sales_by_category":
        cats = tool_output.get("categories") or []
        if not cats:
            return None
        if preferred_type == "donut":
            return _build_generic_donut(
                cats,
                title=custom_title or "Revenue by Category",
                subtitle="Share of fulfilled revenue",
            )
        if preferred_type == "progress-list":
            max_rev = max((float(c["revenue"]) for c in cats), default=1.0) or 1.0
            return validate_widget_spec(
                {
                    "id": _uid("cat-prog"),
                    "type": "progress-list",
                    "title": custom_title or "Sales by Category",
                    "subtitle": "Revenue & margin breakdown",
                    "items": [
                        {
                            "id": f"cat-{i}",
                            "label": str(c["category"]),
                            "sublabel": f"{c['units_sold']} units · {c['margin_pct']}% margin",
                            "value": float(c["revenue"]),
                            "maxValue": max_rev,
                            "displayValue": _fmt_currency(c["revenue"]),
                            "color": PALETTE[i % len(PALETTE)],
                        }
                        for i, c in enumerate(cats[:10])
                    ],
                }
            )
        if preferred_type == "table":
            return _build_generic_table(
                cats,
                title=custom_title or "Sales by Category",
                subtitle="Category revenue, profit, and units sold",
            )
        return validate_widget_spec(
            {
                "id": _uid("cat-chart"),
                "type": "chart",
                "title": custom_title or "Sales & Net Profit by Category",
                "subtitle": "Revenue and profit by category",
                "variant": chart_variant if preferred_type == "chart" else "bar",
                "allowVariantSwitch": True,
                "primaryLabel": "Revenue (৳)",
                "secondaryLabel": "Net Profit (৳)",
                "valuePrefix": "৳",
                "data": [
                    {
                        "label": str(c["category"])[:12],
                        "primary": float(c["revenue"]),
                        "secondary": float(c["net_profit"]),
                    }
                    for c in cats[:10]
                ],
            }
        )

    # 6. Order Status Breakdown -> donut, chart, progress-list, or table
    if tool_name == "get_order_status_breakdown":
        rows = tool_output.get("breakdown") or []
        if not rows:
            return None
        if preferred_type == "chart":
            return _build_generic_chart(
                rows,
                title=custom_title or "Orders by Status",
                subtitle="Order count across statuses",
                variant=chart_variant,
            )
        if preferred_type == "table":
            return _build_generic_table(
                rows,
                title=custom_title or "Order Status Breakdown",
                subtitle="Count, share, and value by status",
                status_filter_key="status",
            )
        if preferred_type == "progress-list":
            return _build_generic_progress_list(
                rows,
                title=custom_title or "Order Status Breakdown",
                subtitle="Order volume by status",
            )
        return validate_widget_spec(
            {
                "id": _uid("status-donut"),
                "type": "donut",
                "title": custom_title or "Order Status Distribution",
                "subtitle": "Order count by status",
                "centerLabel": "Total Orders",
                "centerValue": str(tool_output.get("total_orders", sum(r["count"] for r in rows))),
                "unit": "orders",
                "slices": [
                    {
                        "id": f"st-{i}",
                        "label": str(r["status"]),
                        "value": int(r["count"]),
                        "color": PALETTE[i % len(PALETTE)],
                    }
                    for i, r in enumerate(rows)
                ],
            }
        )

    # 7. Payment Method Breakdown -> donut, chart, progress-list, or table
    if tool_name == "get_payment_method_breakdown":
        methods = tool_output.get("methods") or []
        if not methods:
            return None
        if preferred_type == "chart":
            return _build_generic_chart(
                methods,
                title=custom_title or "Payment Methods Volume",
                subtitle="Total order volume by payment method",
                variant=chart_variant,
            )
        if preferred_type == "table":
            return _build_generic_table(
                methods,
                title=custom_title or "Payment Methods",
                subtitle="Orders and volume by payment method",
            )
        if preferred_type == "progress-list":
            max_v = max((float(m["total_volume"]) for m in methods), default=1.0) or 1.0
            return validate_widget_spec(
                {
                    "id": _uid("pay-prog"),
                    "type": "progress-list",
                    "title": custom_title or "Payment Methods Volume",
                    "subtitle": "Order count & share",
                    "items": [
                        {
                            "id": f"pm-{i}",
                            "label": str(m["payment_method"]),
                            "sublabel": f"{m['orders']} orders ({m['share_pct']}%)",
                            "value": float(m["total_volume"]),
                            "maxValue": max_v,
                            "displayValue": _fmt_currency(m["total_volume"]),
                            "color": PALETTE[i % len(PALETTE)],
                        }
                        for i, m in enumerate(methods)
                    ],
                }
            )
        total_orders = sum(int(m["orders"]) for m in methods)
        return validate_widget_spec(
            {
                "id": _uid("pay-donut"),
                "type": "donut",
                "title": custom_title or "Payment Method Breakdown",
                "subtitle": "Orders by payment method",
                "centerLabel": "Orders",
                "centerValue": str(total_orders),
                "unit": "orders",
                "slices": [
                    {
                        "id": f"pm-{i}",
                        "label": str(m["payment_method"]),
                        "value": int(m["orders"]),
                        "color": PALETTE[i % len(PALETTE)],
                    }
                    for i, m in enumerate(methods)
                ],
            }
        )

    # 8. Customer Segment Breakdown -> donut, chart, progress-list, or table
    if tool_name == "get_customer_segment_breakdown":
        segments = tool_output.get("segments") or []
        if not segments:
            return None
        if preferred_type == "chart":
            return _build_generic_chart(
                segments,
                title=custom_title or "Revenue by Customer Segment",
                subtitle="Fulfilled spend by segment",
                variant=chart_variant,
            )
        if preferred_type == "table":
            return _build_generic_table(
                segments,
                title=custom_title or "Customer Segment Breakdown",
                subtitle="Customers, orders, and revenue by segment",
            )
        if preferred_type == "progress-list":
            max_rev = max((float(s["revenue"]) for s in segments), default=1.0) or 1.0
            return validate_widget_spec(
                {
                    "id": _uid("seg-prog"),
                    "type": "progress-list",
                    "title": custom_title or "Revenue by Customer Segment",
                    "subtitle": "Customers & fulfilled spend",
                    "items": [
                        {
                            "id": f"seg-{i}",
                            "label": str(s["segment"]),
                            "sublabel": f"{s['customers']} customers · {s['fulfilled_orders']} orders",
                            "value": float(s["revenue"]),
                            "maxValue": max_rev,
                            "displayValue": _fmt_currency(s["revenue"]),
                            "color": PALETTE[i % len(PALETTE)],
                        }
                        for i, s in enumerate(segments)
                    ],
                }
            )
        total_rev = sum(float(s["revenue"]) for s in segments)
        return validate_widget_spec(
            {
                "id": _uid("seg-donut"),
                "type": "donut",
                "title": custom_title or "Customer Segment Revenue",
                "subtitle": "Fulfilled revenue share by segment",
                "centerLabel": "Revenue",
                "centerValue": _fmt_currency(total_rev),
                "slices": [
                    {
                        "id": f"seg-{i}",
                        "label": str(s["segment"]),
                        "value": round(float(s["revenue"]), 2),
                        "color": PALETTE[i % len(PALETTE)],
                    }
                    for i, s in enumerate(segments)
                ],
            }
        )

    # 9. Repeat vs One-Time Customers -> donut or chart
    if tool_name == "get_repeat_vs_one_time_customers":
        rows = [
            {"label": "Repeat Buyers (2+)", "count": int(tool_output.get("repeat_buyers", 0))},
            {"label": "One-Time Buyers", "count": int(tool_output.get("one_time_buyers", 0))},
            {"label": "Zero Orders", "count": int(tool_output.get("zero_order_customers", 0))},
        ]
        if preferred_type == "chart":
            return _build_generic_chart(
                rows,
                title=custom_title or "Customer Retention",
                subtitle=f"Repeat buyer rate: {tool_output.get('repeat_buyer_rate_pct', 0)}%",
                variant=chart_variant,
            )
        return validate_widget_spec(
            {
                "id": _uid("ret-donut"),
                "type": "donut",
                "title": custom_title or "Customer Retention Breakdown",
                "subtitle": f"Repeat buyer rate: {tool_output.get('repeat_buyer_rate_pct', 0)}%",
                "centerLabel": "Repeat Rate",
                "centerValue": f"{tool_output.get('repeat_buyer_rate_pct', 0)}%",
                "unit": "customers",
                "slices": [
                    {"id": "rep", "label": "Repeat Buyers (2+)", "value": rows[0]["count"], "color": "#0d9488"},
                    {"id": "one", "label": "One-Time Buyers", "value": rows[1]["count"], "color": "#0284c7"},
                    {"id": "zero", "label": "Zero Orders", "value": rows[2]["count"], "color": "#64748b"},
                ],
            }
        )

    # 10. Discount Impact -> stat-grid
    if tool_name == "get_discount_impact":
        return validate_widget_spec(
            {
                "id": _uid("disc-kpi"),
                "type": "stat-grid",
                "title": custom_title or "Discount Impact Analysis",
                "columns": 3,
                "items": [
                    {
                        "id": "d-total",
                        "label": "Total Discounts Given",
                        "value": _fmt_currency(tool_output.get("total_discount_amount", 0)),
                        "change": f"{tool_output.get('effective_discount_pct', 0)}% of subtotal",
                        "trend": "neutral",
                        "icon": "dollar",
                    },
                    {
                        "id": "d-share",
                        "label": "Discounted Orders",
                        "value": str(tool_output.get("discounted_orders", 0)),
                        "change": f"{tool_output.get('discounted_order_share_pct', 0)}% of orders",
                        "trend": "up",
                        "icon": "activity",
                    },
                    {
                        "id": "d-aov",
                        "label": "Discounted AOV",
                        "value": _fmt_currency(tool_output.get("avg_discounted_order_value", 0)),
                        "change": f"Full-price {_fmt_currency(tool_output.get('avg_full_price_order_value', 0))}",
                        "trend": "neutral",
                        "icon": "trending",
                    },
                ],
            }
        )

    # 11. Cancelled / Refunded Analysis -> insight card (or chart/table if explicitly requested)
    if tool_name == "get_cancelled_refunded_analysis":
        top_cats = tool_output.get("top_affected_categories") or []
        if preferred_type == "chart" and top_cats:
            return _build_generic_chart(
                top_cats,
                title=custom_title or "Lost Value by Category",
                subtitle="Cancelled & refunded orders",
                variant=chart_variant,
            )
        if preferred_type == "table" and top_cats:
            return _build_generic_table(
                top_cats,
                title=custom_title or "Top Affected Categories",
                subtitle="Cancelled & refunded orders impact",
            )
        by_status = tool_output.get("by_status") or []
        highlights = [
            f"{s['status']}: {s['orders']} orders ({_fmt_currency(s['lost_revenue'])} lost)"
            for s in by_status
        ]
        if top_cats:
            top = top_cats[0]
            highlights.append(
                f"Most impacted category: {top['category']} ({top['affected_orders']} orders, {_fmt_currency(top['lost_value'])})"
            )
        return validate_widget_spec(
            {
                "id": _uid("cancel-insight"),
                "type": "insight",
                "title": custom_title or "Cancellations & Refunds Risk Summary",
                "badge": f"{tool_output.get('total_affected_orders', 0)} Orders",
                "tone": "warning",
                "summary": (
                    f"Total lost revenue from cancelled and refunded orders is "
                    f"{_fmt_currency(tool_output.get('total_lost_revenue', 0))}."
                ),
                "highlights": highlights or ["No cancelled or refunded orders found."],
            }
        )

    # 12. Brand Performance -> chart, donut, progress-list, or table
    if tool_name == "get_brand_performance":
        brands = tool_output.get("brands") or []
        if not brands:
            return None
        if preferred_type == "table":
            return _build_generic_table(
                brands,
                title=custom_title or "Brand Performance",
                subtitle="Revenue, units sold, and inventory value by brand",
            )
        if preferred_type == "donut":
            return _build_generic_donut(
                brands,
                title=custom_title or "Revenue Share by Brand",
                subtitle="Top brands by fulfilled revenue",
            )
        if preferred_type == "progress-list":
            return _build_generic_progress_list(
                brands,
                title=custom_title or "Brand Performance",
                subtitle="Fulfilled revenue by brand",
            )
        return validate_widget_spec(
            {
                "id": _uid("brand-chart"),
                "type": "chart",
                "title": custom_title or "Revenue by Brand",
                "subtitle": "Top brands by fulfilled revenue",
                "variant": chart_variant if preferred_type == "chart" else "bar",
                "allowVariantSwitch": True,
                "primaryLabel": "Revenue (৳)",
                "valuePrefix": "৳",
                "data": [
                    {"label": str(b["brand"])[:12], "primary": float(b["revenue"])}
                    for b in brands[:10]
                ],
            }
        )

    # 13. Sales by Region -> progress-list, chart, donut, or table
    if tool_name == "get_sales_by_region":
        regions = tool_output.get("regions") or []
        if not regions:
            return None
        region_kind = str(tool_output.get("group_by", "country")).title()
        if preferred_type == "chart":
            return _build_generic_chart(
                regions,
                title=custom_title or f"Sales by {region_kind}",
                subtitle="Fulfilled revenue by geography",
                variant=chart_variant,
            )
        if preferred_type == "donut":
            return _build_generic_donut(
                regions,
                title=custom_title or f"Sales Share by {region_kind}",
                subtitle="Top geographies by revenue",
            )
        if preferred_type == "table":
            return _build_generic_table(
                regions,
                title=custom_title or f"Top Regions ({region_kind})",
                subtitle="Revenue and order volume by geography",
            )
        max_rev = max((float(r["revenue"]) for r in regions), default=1.0) or 1.0
        return validate_widget_spec(
            {
                "id": _uid("reg-prog"),
                "type": "progress-list",
                "title": custom_title or f"Top Sales by {region_kind}",
                "subtitle": "Fulfilled revenue & order count",
                "items": [
                    {
                        "id": f"reg-{i}",
                        "label": str(r["region"]),
                        "sublabel": f"{r['orders']} orders · {r['customers']} customers",
                        "value": float(r["revenue"]),
                        "maxValue": max_rev,
                        "displayValue": _fmt_currency(r["revenue"]),
                        "color": PALETTE[i % len(PALETTE)],
                    }
                    for i, r in enumerate(regions[:10])
                ],
            }
        )

    # 14. Flexible rendering for ALL other tools (orders, products, customers, SQL, etc.)
    rows = _extract_rows_from_tool_output(tool_output)
    if preferred_type == "insight":
        return _build_generic_insight(tool_name, tool_output, title=default_title)
    if rows and preferred_type == "chart":
        return _build_generic_chart(
            rows,
            title=default_title,
            subtitle="Store analytics chart",
            variant=chart_variant,
        )
    if rows and preferred_type == "donut":
        return _build_generic_donut(
            rows,
            title=default_title,
            subtitle="Proportional breakdown",
        )
    if rows and preferred_type == "progress-list":
        return _build_generic_progress_list(
            rows,
            title=default_title,
            subtitle="Ranked comparison",
        )

    # Default specialized tables
    if tool_name == "get_recent_orders":
        return _build_generic_table(
            tool_output.get("orders") or [],
            title=custom_title or "Recent Orders",
            subtitle="Latest store orders",
            status_filter_key="status",
            columns=[
                {"key": "order_number", "label": "Order", "format": "mono"},
                {"key": "customer_name", "label": "Customer", "format": "text"},
                {"key": "payment_method", "label": "Payment", "format": "text"},
                {"key": "total_amount", "label": "Total", "format": "currency", "align": "right"},
                {"key": "status", "label": "Status", "format": "badge"},
            ],
        )

    if tool_name == "get_order_details":
        order = tool_output.get("order") or {}
        items = order.get("items") or []
        return _build_generic_table(
            items,
            title=custom_title or f"Order {order.get('order_number', '')} Items",
            subtitle=f"Status: {order.get('status', '')} · Total: {_fmt_currency(order.get('total_amount', 0))}",
            columns=[
                {"key": "sku", "label": "SKU", "format": "mono"},
                {"key": "product_name", "label": "Product", "format": "text"},
                {"key": "category", "label": "Category", "format": "text"},
                {"key": "quantity", "label": "Qty", "format": "number", "align": "right"},
                {"key": "unit_price", "label": "Unit Price", "format": "currency", "align": "right"},
                {"key": "line_total", "label": "Line Total", "format": "currency", "align": "right"},
            ],
        )

    if tool_name in ("search_products", "get_top_selling_products", "get_most_profitable_products"):
        return _build_generic_table(
            tool_output.get("products") or [],
            title=default_title,
            subtitle="Store product catalog",
        )

    if tool_name == "get_low_stock_products":
        return _build_generic_table(
            tool_output.get("products") or [],
            title=custom_title or f"Low Stock Products (<= {tool_output.get('threshold', 15)})",
            subtitle=f"{tool_output.get('total_matching', 0)} matching active products",
            status_filter_key="status",
            columns=[
                {"key": "sku", "label": "SKU", "format": "mono"},
                {"key": "name", "label": "Product", "format": "text"},
                {"key": "category", "label": "Category", "format": "text"},
                {"key": "stock_qty", "label": "Stock", "format": "number", "align": "right"},
                {"key": "price", "label": "Price", "format": "currency", "align": "right"},
                {"key": "status", "label": "Alert", "format": "badge"},
            ],
        )

    if tool_name == "get_dead_stock_products":
        return _build_generic_table(
            tool_output.get("products") or [],
            title=custom_title or "Dead Stock / Slow-Moving Products",
            subtitle=f"Tied-up capital: {_fmt_currency(tool_output.get('total_tied_up_capital', 0))}",
        )

    if tool_name == "get_restock_recommendations":
        return _build_generic_table(
            tool_output.get("recommendations") or [],
            title=custom_title or "Restock Recommendations",
            subtitle=f"Target {tool_output.get('target_cover_days', 60)} days stock cover",
        )

    if tool_name in ("get_top_customers", "search_customers", "get_inactive_customers"):
        return _build_generic_table(
            tool_output.get("customers") or [],
            title=default_title,
            subtitle="Customer directory",
            status_filter_key="segment",
        )

    if tool_name == "get_customer_order_history":
        cust = tool_output.get("customer") or {}
        return _build_generic_table(
            tool_output.get("orders") or [],
            title=custom_title or f"Orders — {cust.get('full_name', 'Customer')}",
            subtitle=f"Segment: {cust.get('segment', '')} · LTV: {_fmt_currency(cust.get('lifetime_value', 0))}",
            status_filter_key="status",
        )

    if tool_name == "run_readonly_sql":
        return _build_generic_table(
            tool_output.get("rows") or [],
            title=custom_title or "Analytics Report",
            subtitle=f"{tool_output.get('row_count', 0)} records",
        )

    return None
