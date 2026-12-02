from __future__ import annotations

from typing import Any

from langchain_core.tools import tool
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.orm import joinedload

from ..database import get_session_factory
from ..db_models import Customer, Order, OrderItem, Product
from ._helpers import (
    VALID_ORDER_STATUSES,
    clamp_limit,
    days_ago,
    error_response,
    ok_response,
    to_float,
)


class RecentOrdersInput(BaseModel):
    status: str | None = Field(
        default=None,
        description=f"Optional status filter. Allowed values: {', '.join(VALID_ORDER_STATUSES)}.",
    )
    payment_method: str | None = Field(
        default=None,
        description="Optional payment method filter (e.g. 'Card', 'Bank Transfer', 'Mobile Pay', 'Invoice').",
    )
    min_total: float | None = Field(
        default=None,
        ge=0,
        description="Optional minimum order total_amount filter.",
    )
    days: int | None = Field(
        default=None,
        ge=1,
        le=3650,
        description="Optional lookback period in days.",
    )
    limit: int = Field(default=15, ge=1, le=100, description="Max orders to return.")


@tool(args_schema=RecentOrdersInput)
def get_recent_orders(
    status: str | None = None,
    payment_method: str | None = None,
    min_total: float | None = None,
    days: int | None = None,
    limit: int = 15,
) -> dict[str, Any]:
    """List recent orders with customer info, optional status/payment/amount/date filters."""
    try:
        safe_limit = clamp_limit(limit, default=15, maximum=100)
        filters = []
        if status:
            filters.append(func.lower(Order.status) == status.strip().lower())
        if payment_method:
            filters.append(func.lower(Order.payment_method) == payment_method.strip().lower())
        if min_total is not None:
            filters.append(Order.total_amount >= min_total)
        if days is not None:
            filters.append(Order.ordered_at >= days_ago(days))

        session_local = get_session_factory()
        with session_local() as db:
            rows = (
                db.execute(
                    select(Order)
                    .options(joinedload(Order.customer))
                    .where(*filters)
                    .order_by(Order.ordered_at.desc())
                    .limit(safe_limit)
                )
                .scalars()
                .all()
            )

            orders = [
                {
                    "id": o.id,
                    "order_number": o.order_number,
                    "customer_name": o.customer.full_name if o.customer else "Unknown",
                    "customer_segment": o.customer.segment if o.customer else None,
                    "status": o.status,
                    "payment_method": o.payment_method,
                    "subtotal": to_float(o.subtotal),
                    "discount_amount": to_float(o.discount_amount),
                    "total_amount": to_float(o.total_amount),
                    "ordered_at": o.ordered_at.isoformat(),
                }
                for o in rows
            ]
            return ok_response(count=len(orders), orders=orders)
    except Exception as exc:
        return error_response(f"Failed to fetch recent orders: {exc}")


class OrderDetailsInput(BaseModel):
    order_number: str = Field(
        ...,
        min_length=3,
        max_length=32,
        description="Order number to inspect, e.g. 'ORD-10005'.",
    )


@tool(args_schema=OrderDetailsInput)
def get_order_details(order_number: str) -> dict[str, Any]:
    """Get full details for a specific order including customer profile and itemized line items."""
    try:
        normalized = order_number.strip().upper()
        session_local = get_session_factory()
        with session_local() as db:
            order = (
                db.execute(
                    select(Order)
                    .options(
                        joinedload(Order.customer),
                        joinedload(Order.items).joinedload(OrderItem.product),
                    )
                    .where(func.upper(Order.order_number) == normalized)
                )
                .unique()
                .scalar_one_or_none()
            )

            if order is None:
                return error_response(f"Order '{normalized}' not found.")

            return ok_response(
                order={
                    "id": order.id,
                    "order_number": order.order_number,
                    "status": order.status,
                    "payment_method": order.payment_method,
                    "subtotal": to_float(order.subtotal),
                    "discount_amount": to_float(order.discount_amount),
                    "total_amount": to_float(order.total_amount),
                    "ordered_at": order.ordered_at.isoformat(),
                    "customer": {
                        "id": order.customer.id,
                        "full_name": order.customer.full_name,
                        "email": order.customer.email,
                        "city": order.customer.city,
                        "country": order.customer.country,
                        "segment": order.customer.segment,
                    }
                    if order.customer
                    else None,
                    "items": [
                        {
                            "product_id": item.product_id,
                            "sku": item.product.sku if item.product else None,
                            "product_name": item.product.name if item.product else "Unknown",
                            "category": item.product.category if item.product else None,
                            "quantity": item.quantity,
                            "unit_price": to_float(item.unit_price),
                            "line_total": to_float(item.line_total),
                        }
                        for item in order.items
                    ],
                }
            )
    except Exception as exc:
        return error_response(f"Failed to load order details: {exc}")


class OrderStatusBreakdownInput(BaseModel):
    days: int | None = Field(
        default=None,
        ge=1,
        le=3650,
        description="Optional lookback period in days. Omit for all-time breakdown.",
    )


@tool(args_schema=OrderStatusBreakdownInput)
def get_order_status_breakdown(days: int | None = None) -> dict[str, Any]:
    """Get order count, percentage share, and total amount grouped by order status."""
    try:
        filters = []
        if days is not None:
            filters.append(Order.ordered_at >= days_ago(days))

        session_local = get_session_factory()
        with session_local() as db:
            rows = db.execute(
                select(
                    Order.status,
                    func.count(Order.id).label("order_count"),
                    func.coalesce(func.sum(Order.total_amount), 0).label("total_value"),
                )
                .where(*filters)
                .group_by(Order.status)
                .order_by(desc("order_count"))
            ).all()

            total_orders = sum(int(r.order_count) for r in rows) or 1
            return ok_response(
                period=f"last_{days}_days" if days else "all_time",
                total_orders=sum(int(r.order_count) for r in rows),
                breakdown=[
                    {
                        "status": r.status,
                        "count": int(r.order_count),
                        "share_pct": round((int(r.order_count) / total_orders) * 100, 1),
                        "total_value": to_float(r.total_value),
                    }
                    for r in rows
                ],
            )
    except Exception as exc:
        return error_response(f"Failed to load order status breakdown: {exc}")


class CancelledRefundedAnalysisInput(BaseModel):
    days: int | None = Field(
        default=None,
        ge=1,
        le=3650,
        description="Optional lookback period in days. Omit for all-time analysis.",
    )
    limit: int = Field(default=10, ge=1, le=50, description="Max affected categories/orders to return.")


@tool(args_schema=CancelledRefundedAnalysisInput)
def get_cancelled_refunded_analysis(days: int | None = None, limit: int = 10) -> dict[str, Any]:
    """Analyze cancelled and refunded orders: total lost revenue, status split, and top affected categories."""
    try:
        safe_limit = clamp_limit(limit, default=10, maximum=50)
        filters = [Order.status.in_(("Cancelled", "Refunded"))]
        if days is not None:
            filters.append(Order.ordered_at >= days_ago(days))

        session_local = get_session_factory()
        with session_local() as db:
            status_rows = db.execute(
                select(
                    Order.status,
                    func.count(Order.id).label("order_count"),
                    func.coalesce(func.sum(Order.total_amount), 0).label("lost_revenue"),
                )
                .where(*filters)
                .group_by(Order.status)
            ).all()

            category_rows = db.execute(
                select(
                    Product.category,
                    func.count(func.distinct(Order.id)).label("affected_orders"),
                    func.coalesce(func.sum(OrderItem.line_total), 0).label("lost_value"),
                )
                .join(OrderItem, OrderItem.product_id == Product.id)
                .join(Order, Order.id == OrderItem.order_id)
                .where(*filters)
                .group_by(Product.category)
                .order_by(desc("lost_value"))
                .limit(safe_limit)
            ).all()

            total_lost = round(sum(to_float(r.lost_revenue) for r in status_rows), 2)
            total_count = sum(int(r.order_count) for r in status_rows)

            return ok_response(
                period=f"last_{days}_days" if days else "all_time",
                total_affected_orders=total_count,
                total_lost_revenue=total_lost,
                by_status=[
                    {
                        "status": r.status,
                        "orders": int(r.order_count),
                        "lost_revenue": to_float(r.lost_revenue),
                    }
                    for r in status_rows
                ],
                top_affected_categories=[
                    {
                        "category": r.category,
                        "affected_orders": int(r.affected_orders),
                        "lost_value": to_float(r.lost_value),
                    }
                    for r in category_rows
                ],
            )
    except Exception as exc:
        return error_response(f"Failed to analyze cancellations/refunds: {exc}")


ORDER_TOOLS = [
    get_recent_orders,
    get_order_details,
    get_order_status_breakdown,
    get_cancelled_refunded_analysis,
]
