from __future__ import annotations

from langchain_core.tools import BaseTool

from .analytics_tools import (
    ANALYTICS_TOOLS,
    compare_periods,
    get_brand_performance,
    get_business_kpis,
    get_discount_impact,
    get_most_profitable_products,
    get_payment_method_breakdown,
    get_profit_summary,
    get_revenue_trend,
    get_sales_by_category,
    get_sales_by_region,
)
from .customer_tools import (
    CUSTOMER_TOOLS,
    get_customer_order_history,
    get_customer_segment_breakdown,
    get_inactive_customers,
    get_repeat_vs_one_time_customers,
    get_top_customers,
    search_customers,
)
from .dashboard_tools import (
    DASHBOARD_TOOLS,
    clear_dashboard_widgets,
    delete_dashboard_widget,
    list_dashboard_widgets,
    move_dashboard_widget,
    rename_dashboard_widget,
)
from .order_tools import (
    ORDER_TOOLS,
    get_cancelled_refunded_analysis,
    get_order_details,
    get_order_status_breakdown,
    get_recent_orders,
)
from .product_tools import (
    PRODUCT_TOOLS,
    get_dead_stock_products,
    get_low_stock_products,
    get_restock_recommendations,
    get_top_selling_products,
    search_products,
)
from .sql_tool import SQL_TOOLS, get_database_schema, run_readonly_sql
from .write_tools import (
    WRITE_TOOLS,
    bulk_update_order_status,
    create_customer,
    create_order,
    create_product,
    toggle_product_active,
    update_customer,
    update_order_status,
    update_product,
    update_product_price,
    update_product_stock,
)

READ_ONLY_TOOLS: list[BaseTool] = [
    *ANALYTICS_TOOLS,
    *ORDER_TOOLS,
    *PRODUCT_TOOLS,
    *CUSTOMER_TOOLS,
    *SQL_TOOLS,
    *DASHBOARD_TOOLS,
]

ALL_TOOLS: list[BaseTool] = [
    *READ_ONLY_TOOLS,
    *WRITE_TOOLS,
]


def get_tools(include_write: bool = False) -> list[BaseTool]:
    """Return production tool list. Defaults to read-only tools for safety."""
    return list(ALL_TOOLS if include_write else READ_ONLY_TOOLS)


__all__ = [
    "ALL_TOOLS",
    "ANALYTICS_TOOLS",
    "CUSTOMER_TOOLS",
    "DASHBOARD_TOOLS",
    "ORDER_TOOLS",
    "PRODUCT_TOOLS",
    "READ_ONLY_TOOLS",
    "SQL_TOOLS",
    "WRITE_TOOLS",
    "bulk_update_order_status",
    "clear_dashboard_widgets",
    "compare_periods",
    "create_customer",
    "create_order",
    "create_product",
    "delete_dashboard_widget",
    "get_brand_performance",
    "get_business_kpis",
    "get_cancelled_refunded_analysis",
    "get_customer_order_history",
    "get_customer_segment_breakdown",
    "get_database_schema",
    "get_dead_stock_products",
    "get_discount_impact",
    "get_inactive_customers",
    "get_low_stock_products",
    "get_most_profitable_products",
    "get_order_details",
    "get_order_status_breakdown",
    "get_payment_method_breakdown",
    "get_profit_summary",
    "get_recent_orders",
    "get_repeat_vs_one_time_customers",
    "get_restock_recommendations",
    "get_revenue_trend",
    "get_sales_by_category",
    "get_sales_by_region",
    "get_tools",
    "get_top_customers",
    "get_top_selling_products",
    "list_dashboard_widgets",
    "move_dashboard_widget",
    "rename_dashboard_widget",
    "run_readonly_sql",
    "search_customers",
    "search_products",
    "toggle_product_active",
    "update_customer",
    "update_order_status",
    "update_product",
    "update_product_price",
    "update_product_stock",
]
