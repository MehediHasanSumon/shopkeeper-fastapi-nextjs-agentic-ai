from __future__ import annotations

from datetime import timedelta
from typing import Any, Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field
from sqlalchemy import case, desc, func, select

from ..database import get_session_factory
from ..db_models import Customer, Order, OrderItem, Product
from ._helpers import (
    REVENUE_STATUSES,
    clamp_limit,
    days_ago,
    error_response,
    ok_response,
    to_float,
    utc_now,
)


class BusinessKpisInput(BaseModel):
    days: int | None = Field(
        default=None,
        ge=1,
        le=3650,
        description="Optional lookback window in days (e.g. 30, 90). Omit for all-time KPIs.",
    )


@tool(args_schema=BusinessKpisInput)
def get_business_kpis(days: int | None = None) -> dict[str, Any]:
    """Get core business KPIs: total revenue, total orders, AOV, customers, active products, and fulfillment counts."""
    try:
        session_local = get_session_factory()
        with session_local() as db:
            order_filters = []
            if days is not None:
                order_filters.append(Order.ordered_at >= days_ago(days))

            order_stats = db.execute(
                select(
                    func.count(Order.id).label("total_orders"),
                    func.coalesce(
                        func.sum(
                            case(
                                (Order.status.in_(REVENUE_STATUSES), Order.total_amount),
                                else_=0,
                            )
                        ),
                        0,
                    ).label("total_revenue"),
                    func.coalesce(
                        func.sum(
                            case(
                                (Order.status.in_(REVENUE_STATUSES), 1),
                                else_=0,
                            )
                        ),
                        0,
                    ).label("fulfilled_orders"),
                    func.coalesce(
                        func.sum(case((Order.status == "Pending", 1), else_=0)),
                        0,
                    ).label("pending_orders"),
                    func.coalesce(
                        func.sum(
                            case(
                                (Order.status.in_(("Cancelled", "Refunded")), 1),
                                else_=0,
                            )
                        ),
                        0,
                    ).label("cancelled_or_refunded"),
                ).where(*order_filters)
            ).one()

            total_customers = db.scalar(select(func.count(Customer.id))) or 0
            product_stats = db.execute(
                select(
                    func.count(Product.id).label("total_products"),
                    func.coalesce(
                        func.sum(case((Product.is_active.is_(True), 1), else_=0)), 0
                    ).label("active_products"),
                    func.coalesce(
                        func.sum(
                            case(
                                (
                                    (Product.is_active.is_(True)) & (Product.stock_qty <= 15),
                                    1,
                                ),
                                else_=0,
                            )
                        ),
                        0,
                    ).label("low_stock_products"),
                )
            ).one()

            revenue = to_float(order_stats.total_revenue)
            fulfilled = int(order_stats.fulfilled_orders or 0)
            aov = round(revenue / fulfilled, 2) if fulfilled > 0 else 0.0

            return ok_response(
                period=f"last_{days}_days" if days else "all_time",
                kpis={
                    "total_revenue": revenue,
                    "total_orders": int(order_stats.total_orders or 0),
                    "fulfilled_orders": fulfilled,
                    "pending_orders": int(order_stats.pending_orders or 0),
                    "cancelled_or_refunded_orders": int(order_stats.cancelled_or_refunded or 0),
                    "average_order_value": aov,
                    "total_customers": int(total_customers),
                    "total_products": int(product_stats.total_products or 0),
                    "active_products": int(product_stats.active_products or 0),
                    "low_stock_products": int(product_stats.low_stock_products or 0),
                },
            )
    except Exception as exc:
        return error_response(f"Failed to compute business KPIs: {exc}")


class RevenueTrendInput(BaseModel):
    granularity: Literal["month", "week"] = Field(
        default="month",
        description="Time bucket granularity: 'month' or 'week'.",
    )
    days: int = Field(
        default=180,
        ge=7,
        le=730,
        description="Number of past days to include in the trend (default 180).",
    )


@tool(args_schema=RevenueTrendInput)
def get_revenue_trend(granularity: Literal["month", "week"] = "month", days: int = 180) -> dict[str, Any]:
    """Get revenue and order count trend over time grouped by month or week for charts."""
    try:
        session_local = get_session_factory()
        with session_local() as db:
            bucket = func.date_trunc(granularity, Order.ordered_at).label("bucket")
            rows = db.execute(
                select(
                    bucket,
                    func.count(Order.id).label("order_count"),
                    func.coalesce(
                        func.sum(
                            case(
                                (Order.status.in_(REVENUE_STATUSES), Order.total_amount),
                                else_=0,
                            )
                        ),
                        0,
                    ).label("revenue"),
                )
                .where(Order.ordered_at >= days_ago(days))
                .group_by(bucket)
                .order_by(bucket.asc())
            ).all()

            series = [
                {
                    "period": (
                        r.bucket.strftime("%b %Y")
                        if granularity == "month"
                        else r.bucket.strftime("%Y-%m-%d")
                    ),
                    "revenue": to_float(r.revenue),
                    "orders": int(r.order_count),
                }
                for r in rows
            ]
            return ok_response(granularity=granularity, days=days, series=series)
    except Exception as exc:
        return error_response(f"Failed to load revenue trend: {exc}")


class SalesByCategoryInput(BaseModel):
    days: int | None = Field(
        default=None,
        ge=1,
        le=3650,
        description="Optional lookback period in days. Omit for all-time category sales.",
    )


@tool(args_schema=SalesByCategoryInput)
def get_sales_by_category(days: int | None = None) -> dict[str, Any]:
    """Get revenue, units sold, cost, net profit, and margin percentage grouped by product category."""
    try:
        session_local = get_session_factory()
        with session_local() as db:
            filters = [Order.status.in_(REVENUE_STATUSES)]
            if days is not None:
                filters.append(Order.ordered_at >= days_ago(days))

            rows = db.execute(
                select(
                    Product.category,
                    func.coalesce(func.sum(OrderItem.quantity), 0).label("units_sold"),
                    func.coalesce(func.sum(OrderItem.line_total), 0).label("revenue"),
                    func.coalesce(func.sum(OrderItem.quantity * Product.cost), 0).label("cogs"),
                    func.count(func.distinct(Order.id)).label("order_count"),
                )
                .join(OrderItem, OrderItem.product_id == Product.id)
                .join(Order, Order.id == OrderItem.order_id)
                .where(*filters)
                .group_by(Product.category)
                .order_by(desc("revenue"))
            ).all()

            categories = []
            for r in rows:
                rev = to_float(r.revenue)
                cogs = to_float(r.cogs)
                profit = round(rev - cogs, 2)
                margin_pct = round((profit / rev) * 100, 1) if rev > 0 else 0.0
                categories.append(
                    {
                        "category": r.category,
                        "revenue": rev,
                        "cogs": cogs,
                        "net_profit": profit,
                        "margin_pct": margin_pct,
                        "units_sold": int(r.units_sold),
                        "orders": int(r.order_count),
                    }
                )

            return ok_response(
                period=f"last_{days}_days" if days else "all_time",
                categories=categories,
            )
    except Exception as exc:
        return error_response(f"Failed to load sales by category: {exc}")


class ProfitSummaryInput(BaseModel):
    days: int = Field(
        default=180,
        ge=7,
        le=3650,
        description="Lookback window in days for profit summary (default 180).",
    )


@tool(args_schema=ProfitSummaryInput)
def get_profit_summary(days: int = 180) -> dict[str, Any]:
    """Calculate overall and monthly gross revenue, COGS, net profit, and profit margin percentage."""
    try:
        session_local = get_session_factory()
        with session_local() as db:
            bucket = func.date_trunc("month", Order.ordered_at).label("month")
            rows = db.execute(
                select(
                    bucket,
                    func.coalesce(func.sum(OrderItem.line_total), 0).label("gross_revenue"),
                    func.coalesce(func.sum(OrderItem.quantity * Product.cost), 0).label("cogs"),
                )
                .join(OrderItem, OrderItem.order_id == Order.id)
                .join(Product, Product.id == OrderItem.product_id)
                .where(
                    Order.status.in_(REVENUE_STATUSES),
                    Order.ordered_at >= days_ago(days),
                )
                .group_by(bucket)
                .order_by(bucket.asc())
            ).all()

            monthly = []
            total_rev = 0.0
            total_cogs = 0.0
            for r in rows:
                rev = to_float(r.gross_revenue)
                cogs = to_float(r.cogs)
                profit = round(rev - cogs, 2)
                margin = round((profit / rev) * 100, 1) if rev > 0 else 0.0
                total_rev += rev
                total_cogs += cogs
                monthly.append(
                    {
                        "month": r.month.strftime("%b %Y"),
                        "revenue": rev,
                        "cogs": cogs,
                        "net_profit": profit,
                        "margin_pct": margin,
                    }
                )

            total_profit = round(total_rev - total_cogs, 2)
            overall_margin = round((total_profit / total_rev) * 100, 1) if total_rev > 0 else 0.0

            return ok_response(
                days=days,
                summary={
                    "gross_revenue": round(total_rev, 2),
                    "total_cogs": round(total_cogs, 2),
                    "net_profit": total_profit,
                    "margin_pct": overall_margin,
                },
                monthly=monthly,
            )
    except Exception as exc:
        return error_response(f"Failed to calculate profit summary: {exc}")


class MostProfitableProductsInput(BaseModel):
    limit: int = Field(default=10, ge=1, le=50, description="Number of products to return.")
    order: Literal["desc", "asc"] = Field(
        default="desc",
        description="'desc' for most profitable products, 'asc' for lowest profit products.",
    )


@tool(args_schema=MostProfitableProductsInput)
def get_most_profitable_products(limit: int = 10, order: Literal["desc", "asc"] = "desc") -> dict[str, Any]:
    """Rank products by realized net profit and profit margin from fulfilled orders."""
    try:
        safe_limit = clamp_limit(limit, default=10, maximum=50)
        session_local = get_session_factory()
        with session_local() as db:
            net_profit_expr = func.coalesce(
                func.sum(OrderItem.line_total - (OrderItem.quantity * Product.cost)),
                0,
            ).label("net_profit")

            order_col = net_profit_expr.desc() if order == "desc" else net_profit_expr.asc()

            rows = db.execute(
                select(
                    Product.id,
                    Product.sku,
                    Product.name,
                    Product.category,
                    Product.brand,
                    func.coalesce(func.sum(OrderItem.quantity), 0).label("units_sold"),
                    func.coalesce(func.sum(OrderItem.line_total), 0).label("revenue"),
                    net_profit_expr,
                )
                .join(OrderItem, OrderItem.product_id == Product.id)
                .join(Order, Order.id == OrderItem.order_id)
                .where(Order.status.in_(REVENUE_STATUSES))
                .group_by(Product.id)
                .order_by(order_col)
                .limit(safe_limit)
            ).all()

            products = []
            for r in rows:
                rev = to_float(r.revenue)
                profit = to_float(r.net_profit)
                margin = round((profit / rev) * 100, 1) if rev > 0 else 0.0
                products.append(
                    {
                        "id": r.id,
                        "sku": r.sku,
                        "name": r.name,
                        "category": r.category,
                        "brand": r.brand,
                        "units_sold": int(r.units_sold),
                        "revenue": rev,
                        "net_profit": profit,
                        "margin_pct": margin,
                    }
                )
            return ok_response(order=order, count=len(products), products=products)
    except Exception as exc:
        return error_response(f"Failed to rank profitable products: {exc}")


class DiscountImpactInput(BaseModel):
    days: int | None = Field(
        default=None,
        ge=1,
        le=3650,
        description="Optional lookback window in days. Omit for all-time discount impact.",
    )


@tool(args_schema=DiscountImpactInput)
def get_discount_impact(days: int | None = None) -> dict[str, Any]:
    """Analyze total discounts given, discounted vs full-price order counts, and average order value."""
    try:
        session_local = get_session_factory()
        with session_local() as db:
            filters = []
            if days is not None:
                filters.append(Order.ordered_at >= days_ago(days))

            row = db.execute(
                select(
                    func.count(Order.id).label("total_orders"),
                    func.coalesce(
                        func.sum(case((Order.discount_amount > 0, 1), else_=0)), 0
                    ).label("discounted_orders"),
                    func.coalesce(func.sum(Order.discount_amount), 0).label("total_discount"),
                    func.coalesce(func.sum(Order.subtotal), 0).label("total_subtotal"),
                    func.coalesce(
                        func.avg(case((Order.discount_amount > 0, Order.total_amount), else_=None)),
                        0,
                    ).label("avg_discounted_order"),
                    func.coalesce(
                        func.avg(case((Order.discount_amount == 0, Order.total_amount), else_=None)),
                        0,
                    ).label("avg_full_price_order"),
                ).where(*filters)
            ).one()

            total_orders = int(row.total_orders or 0)
            discounted_orders = int(row.discounted_orders or 0)
            total_discount = to_float(row.total_discount)
            total_subtotal = to_float(row.total_subtotal)
            effective_discount_pct = (
                round((total_discount / total_subtotal) * 100, 2) if total_subtotal > 0 else 0.0
            )

            return ok_response(
                period=f"last_{days}_days" if days else "all_time",
                total_orders=total_orders,
                discounted_orders=discounted_orders,
                full_price_orders=total_orders - discounted_orders,
                discounted_order_share_pct=(
                    round((discounted_orders / total_orders) * 100, 1) if total_orders > 0 else 0.0
                ),
                total_discount_amount=total_discount,
                effective_discount_pct=effective_discount_pct,
                avg_discounted_order_value=to_float(row.avg_discounted_order),
                avg_full_price_order_value=to_float(row.avg_full_price_order),
            )
    except Exception as exc:
        return error_response(f"Failed to analyze discount impact: {exc}")


class ComparePeriodsInput(BaseModel):
    days: int = Field(
        default=30,
        ge=7,
        le=180,
        description="Window length in days to compare current period vs immediately preceding period (e.g. 30 compares last 30d vs prior 30d).",
    )


@tool(args_schema=ComparePeriodsInput)
def compare_periods(days: int = 30) -> dict[str, Any]:
    """Compare current N-day period against the previous N-day period for revenue, orders, and AOV."""
    try:
        session_local = get_session_factory()
        now = utc_now()
        current_start = now - timedelta(days=days)
        previous_start = now - timedelta(days=days * 2)

        with session_local() as db:
            is_curr = Order.ordered_at >= current_start
            is_prev = (Order.ordered_at >= previous_start) & (Order.ordered_at < current_start)
            is_rev = Order.status.in_(REVENUE_STATUSES)

            res = db.execute(
                select(
                    func.coalesce(func.sum(case((is_curr, 1), else_=0)), 0).label("c_orders"),
                    func.coalesce(
                        func.sum(case((is_curr & is_rev, 1), else_=0)), 0
                    ).label("c_fulfilled"),
                    func.coalesce(
                        func.sum(case((is_curr & is_rev, Order.total_amount), else_=0)), 0
                    ).label("c_revenue"),
                    func.coalesce(func.sum(case((is_prev, 1), else_=0)), 0).label("p_orders"),
                    func.coalesce(
                        func.sum(case((is_prev & is_rev, 1), else_=0)), 0
                    ).label("p_fulfilled"),
                    func.coalesce(
                        func.sum(case((is_prev & is_rev, Order.total_amount), else_=0)), 0
                    ).label("p_revenue"),
                ).where(Order.ordered_at >= previous_start, Order.ordered_at < now)
            ).one()

            c_rev = to_float(res.c_revenue)
            c_ful = int(res.c_fulfilled or 0)
            p_rev = to_float(res.p_revenue)
            p_ful = int(res.p_fulfilled or 0)

            current = {
                "orders": int(res.c_orders or 0),
                "fulfilled_orders": c_ful,
                "revenue": c_rev,
                "aov": round(c_rev / c_ful, 2) if c_ful > 0 else 0.0,
            }
            previous = {
                "orders": int(res.p_orders or 0),
                "fulfilled_orders": p_ful,
                "revenue": p_rev,
                "aov": round(p_rev / p_ful, 2) if p_ful > 0 else 0.0,
            }

        def pct_change(curr: float, prev: float) -> float | None:
            if prev == 0:
                return None
            return round(((curr - prev) / prev) * 100, 1)

        return ok_response(
            window_days=days,
            current_period=current,
            previous_period=previous,
            change_pct={
                "revenue_pct": pct_change(float(current["revenue"]), float(previous["revenue"])),
                "orders_pct": pct_change(float(current["orders"]), float(previous["orders"])),
                "aov_pct": pct_change(float(current["aov"]), float(previous["aov"])),
            },
        )
    except Exception as exc:
        return error_response(f"Failed to compare periods: {exc}")


class BrandPerformanceInput(BaseModel):
    limit: int = Field(default=12, ge=1, le=50, description="Max brands to return.")


@tool(args_schema=BrandPerformanceInput)
def get_brand_performance(limit: int = 12) -> dict[str, Any]:
    """Get brand-wise revenue, units sold, product count, and current inventory stock value."""
    try:
        safe_limit = clamp_limit(limit, default=12, maximum=50)
        session_local = get_session_factory()
        with session_local() as db:
            sales_subq = (
                select(
                    Product.brand.label("brand"),
                    func.coalesce(func.sum(OrderItem.quantity), 0).label("units_sold"),
                    func.coalesce(func.sum(OrderItem.line_total), 0).label("revenue"),
                )
                .join(OrderItem, OrderItem.product_id == Product.id)
                .join(Order, Order.id == OrderItem.order_id)
                .where(Order.status.in_(REVENUE_STATUSES))
                .group_by(Product.brand)
                .subquery()
            )

            rows = db.execute(
                select(
                    Product.brand,
                    func.count(Product.id).label("sku_count"),
                    func.coalesce(func.sum(Product.stock_qty * Product.cost), 0).label("inventory_cost_value"),
                    func.coalesce(sales_subq.c.units_sold, 0).label("units_sold"),
                    func.coalesce(sales_subq.c.revenue, 0).label("revenue"),
                )
                .outerjoin(sales_subq, sales_subq.c.brand == Product.brand)
                .group_by(Product.brand, sales_subq.c.units_sold, sales_subq.c.revenue)
                .order_by(desc("revenue"))
                .limit(safe_limit)
            ).all()

            return ok_response(
                brands=[
                    {
                        "brand": r.brand,
                        "sku_count": int(r.sku_count),
                        "units_sold": int(r.units_sold),
                        "revenue": to_float(r.revenue),
                        "inventory_cost_value": to_float(r.inventory_cost_value),
                    }
                    for r in rows
                ]
            )
    except Exception as exc:
        return error_response(f"Failed to load brand performance: {exc}")


class SalesByRegionInput(BaseModel):
    group_by: Literal["country", "city"] = Field(
        default="country",
        description="Group geography by 'country' or 'city'.",
    )
    limit: int = Field(default=10, ge=1, le=50, description="Top regions to return.")


@tool(args_schema=SalesByRegionInput)
def get_sales_by_region(group_by: Literal["country", "city"] = "country", limit: int = 10) -> dict[str, Any]:
    """Get top countries or cities ranked by fulfilled revenue and order count."""
    try:
        safe_limit = clamp_limit(limit, default=10, maximum=50)
        session_local = get_session_factory()
        with session_local() as db:
            col = Customer.country if group_by == "country" else Customer.city
            rows = db.execute(
                select(
                    col.label("region"),
                    func.count(func.distinct(Customer.id)).label("customers"),
                    func.count(Order.id).label("orders"),
                    func.coalesce(func.sum(Order.total_amount), 0).label("revenue"),
                )
                .join(Order, Order.customer_id == Customer.id)
                .where(Order.status.in_(REVENUE_STATUSES))
                .group_by(col)
                .order_by(desc("revenue"))
                .limit(safe_limit)
            ).all()

            return ok_response(
                group_by=group_by,
                regions=[
                    {
                        "region": r.region,
                        "customers": int(r.customers),
                        "orders": int(r.orders),
                        "revenue": to_float(r.revenue),
                    }
                    for r in rows
                ],
            )
    except Exception as exc:
        return error_response(f"Failed to load regional sales: {exc}")


class PaymentMethodBreakdownInput(BaseModel):
    days: int | None = Field(
        default=None,
        ge=1,
        le=3650,
        description="Optional lookback window in days. Omit for all-time breakdown.",
    )


@tool(args_schema=PaymentMethodBreakdownInput)
def get_payment_method_breakdown(days: int | None = None) -> dict[str, Any]:
    """Get order count, share percentage, total volume, and average order value by payment method."""
    try:
        session_local = get_session_factory()
        with session_local() as db:
            filters = []
            if days is not None:
                filters.append(Order.ordered_at >= days_ago(days))

            rows = db.execute(
                select(
                    Order.payment_method,
                    func.count(Order.id).label("order_count"),
                    func.coalesce(func.sum(Order.total_amount), 0).label("total_volume"),
                    func.coalesce(func.avg(Order.total_amount), 0).label("avg_order"),
                )
                .where(*filters)
                .group_by(Order.payment_method)
                .order_by(desc("total_volume"))
            ).all()

            total_orders = sum(int(r.order_count) for r in rows) or 1
            return ok_response(
                period=f"last_{days}_days" if days else "all_time",
                methods=[
                    {
                        "payment_method": r.payment_method,
                        "orders": int(r.order_count),
                        "share_pct": round((int(r.order_count) / total_orders) * 100, 1),
                        "total_volume": to_float(r.total_volume),
                        "avg_order_value": to_float(r.avg_order),
                    }
                    for r in rows
                ],
            )
    except Exception as exc:
        return error_response(f"Failed to load payment breakdown: {exc}")


ANALYTICS_TOOLS = [
    get_business_kpis,
    get_revenue_trend,
    get_sales_by_category,
    get_profit_summary,
    get_most_profitable_products,
    get_discount_impact,
    compare_periods,
    get_brand_performance,
    get_sales_by_region,
    get_payment_method_breakdown,
]
