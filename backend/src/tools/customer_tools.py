from __future__ import annotations

from typing import Any

from langchain_core.tools import tool
from pydantic import BaseModel, Field
from sqlalchemy import case, desc, func, or_, select

from ..database import get_session_factory
from ..db_models import Customer, Order
from ._helpers import (
    REVENUE_STATUSES,
    VALID_CUSTOMER_SEGMENTS,
    clamp_limit,
    days_ago,
    error_response,
    ok_response,
    to_float,
)


class TopCustomersInput(BaseModel):
    segment: str | None = Field(
        default=None,
        description=f"Optional segment filter: {', '.join(VALID_CUSTOMER_SEGMENTS)}.",
    )
    limit: int = Field(default=10, ge=1, le=50, description="Number of top customers to return.")


@tool(args_schema=TopCustomersInput)
def get_top_customers(segment: str | None = None, limit: int = 10) -> dict[str, Any]:
    """Get highest-spending customers with order count, total lifetime spend, and AOV."""
    try:
        safe_limit = clamp_limit(limit, default=10, maximum=50)
        filters = [Order.status.in_(REVENUE_STATUSES)]
        if segment:
            filters.append(func.lower(Customer.segment) == segment.strip().lower())

        session_local = get_session_factory()
        with session_local() as db:
            rows = db.execute(
                select(
                    Customer.id,
                    Customer.full_name,
                    Customer.email,
                    Customer.city,
                    Customer.country,
                    Customer.segment,
                    func.count(Order.id).label("order_count"),
                    func.coalesce(func.sum(Order.total_amount), 0).label("total_spend"),
                    func.max(Order.ordered_at).label("last_order_at"),
                )
                .join(Order, Order.customer_id == Customer.id)
                .where(*filters)
                .group_by(Customer.id)
                .order_by(desc("total_spend"))
                .limit(safe_limit)
            ).all()

            customers = []
            for r in rows:
                spend = to_float(r.total_spend)
                cnt = int(r.order_count)
                customers.append(
                    {
                        "id": r.id,
                        "full_name": r.full_name,
                        "email": r.email,
                        "city": r.city,
                        "country": r.country,
                        "segment": r.segment,
                        "order_count": cnt,
                        "total_spend": spend,
                        "avg_order_value": round(spend / cnt, 2) if cnt > 0 else 0.0,
                        "last_order_at": r.last_order_at.isoformat() if r.last_order_at else None,
                    }
                )
            return ok_response(count=len(customers), customers=customers)
    except Exception as exc:
        return error_response(f"Failed to load top customers: {exc}")


class SearchCustomersInput(BaseModel):
    query: str | None = Field(
        default=None,
        max_length=120,
        description="Search substring matching customer full name or email.",
    )
    segment: str | None = Field(
        default=None,
        description=f"Optional segment filter: {', '.join(VALID_CUSTOMER_SEGMENTS)}.",
    )
    city: str | None = Field(default=None, description="Optional city substring filter.")
    country: str | None = Field(default=None, description="Optional country substring filter.")
    limit: int = Field(default=20, ge=1, le=100, description="Max customers to return.")


@tool(args_schema=SearchCustomersInput)
def search_customers(
    query: str | None = None,
    segment: str | None = None,
    city: str | None = None,
    country: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """Search customers by name, email, segment, city, or country."""
    try:
        safe_limit = clamp_limit(limit, default=20, maximum=100)
        filters = []
        if query:
            pattern = f"%{query.strip()}%"
            filters.append(or_(Customer.full_name.ilike(pattern), Customer.email.ilike(pattern)))
        if segment:
            filters.append(func.lower(Customer.segment) == segment.strip().lower())
        if city:
            filters.append(Customer.city.ilike(f"%{city.strip()}%"))
        if country:
            filters.append(Customer.country.ilike(f"%{country.strip()}%"))

        session_local = get_session_factory()
        with session_local() as db:
            rows = (
                db.execute(
                    select(Customer)
                    .where(*filters)
                    .order_by(Customer.created_at.desc())
                    .limit(safe_limit)
                )
                .scalars()
                .all()
            )

            return ok_response(
                count=len(rows),
                customers=[
                    {
                        "id": c.id,
                        "full_name": c.full_name,
                        "email": c.email,
                        "phone": c.phone,
                        "city": c.city,
                        "country": c.country,
                        "segment": c.segment,
                        "created_at": c.created_at.isoformat(),
                    }
                    for c in rows
                ],
            )
    except Exception as exc:
        return error_response(f"Failed to search customers: {exc}")


@tool
def get_customer_segment_breakdown() -> dict[str, Any]:
    """Get customer count, order count, total revenue, and average spend grouped by customer segment."""
    try:
        session_local = get_session_factory()
        with session_local() as db:
            order_subq = (
                select(
                    Order.customer_id.label("customer_id"),
                    func.count(Order.id).label("order_count"),
                    func.coalesce(func.sum(Order.total_amount), 0).label("revenue"),
                )
                .where(Order.status.in_(REVENUE_STATUSES))
                .group_by(Order.customer_id)
                .subquery()
            )

            rows = db.execute(
                select(
                    Customer.segment,
                    func.count(Customer.id).label("customer_count"),
                    func.coalesce(func.sum(order_subq.c.order_count), 0).label("orders"),
                    func.coalesce(func.sum(order_subq.c.revenue), 0).label("revenue"),
                )
                .outerjoin(order_subq, order_subq.c.customer_id == Customer.id)
                .group_by(Customer.segment)
                .order_by(desc("revenue"))
            ).all()

            segments = []
            for r in rows:
                cust_cnt = int(r.customer_count)
                rev = to_float(r.revenue)
                segments.append(
                    {
                        "segment": r.segment,
                        "customers": cust_cnt,
                        "fulfilled_orders": int(r.orders),
                        "revenue": rev,
                        "avg_spend_per_customer": round(rev / cust_cnt, 2) if cust_cnt > 0 else 0.0,
                    }
                )
            return ok_response(segments=segments)
    except Exception as exc:
        return error_response(f"Failed to load segment breakdown: {exc}")


class CustomerOrderHistoryInput(BaseModel):
    customer_id: int | None = Field(default=None, ge=1, description="Exact customer ID.")
    email: str | None = Field(default=None, description="Exact customer email address.")
    name: str | None = Field(default=None, description="Partial or full customer name.")


@tool(args_schema=CustomerOrderHistoryInput)
def get_customer_order_history(
    customer_id: int | None = None,
    email: str | None = None,
    name: str | None = None,
) -> dict[str, Any]:
    """Get a customer's profile, lifetime value (LTV), and full order history by ID, email, or name."""
    try:
        if customer_id is None and not email and not name:
            return error_response("Provide at least one of customer_id, email, or name.")

        session_local = get_session_factory()
        with session_local() as db:
            stmt = select(Customer)
            if customer_id is not None:
                stmt = stmt.where(Customer.id == customer_id)
            elif email:
                stmt = stmt.where(func.lower(Customer.email) == email.strip().lower())
            else:
                stmt = stmt.where(Customer.full_name.ilike(f"%{name.strip()}%"))

            customer = db.execute(stmt.limit(1)).scalar_one_or_none()
            if customer is None:
                return error_response("Matching customer not found.")

            orders = (
                db.execute(
                    select(Order)
                    .where(Order.customer_id == customer.id)
                    .order_by(Order.ordered_at.desc())
                )
                .scalars()
                .all()
            )

            ltv = round(
                sum(to_float(o.total_amount) for o in orders if o.status in REVENUE_STATUSES),
                2,
            )

            return ok_response(
                customer={
                    "id": customer.id,
                    "full_name": customer.full_name,
                    "email": customer.email,
                    "phone": customer.phone,
                    "city": customer.city,
                    "country": customer.country,
                    "segment": customer.segment,
                    "lifetime_value": ltv,
                    "total_orders": len(orders),
                },
                orders=[
                    {
                        "order_number": o.order_number,
                        "status": o.status,
                        "payment_method": o.payment_method,
                        "total_amount": to_float(o.total_amount),
                        "ordered_at": o.ordered_at.isoformat(),
                    }
                    for o in orders
                ],
            )
    except Exception as exc:
        return error_response(f"Failed to load customer order history: {exc}")


@tool
def get_repeat_vs_one_time_customers() -> dict[str, Any]:
    """Analyze customer retention: repeat buyers (2+ orders), one-time buyers (1 order), and zero-order customers."""
    try:
        session_local = get_session_factory()
        with session_local() as db:
            per_cust = (
                select(
                    Customer.id.label("cid"),
                    func.count(Order.id).label("order_count"),
                )
                .outerjoin(Order, Order.customer_id == Customer.id)
                .group_by(Customer.id)
                .subquery()
            )
            agg = db.execute(
                select(
                    func.count(per_cust.c.cid).label("total"),
                    func.coalesce(
                        func.sum(case((per_cust.c.order_count >= 2, 1), else_=0)), 0
                    ).label("repeat_buyers"),
                    func.coalesce(
                        func.sum(case((per_cust.c.order_count == 1, 1), else_=0)), 0
                    ).label("one_time_buyers"),
                    func.coalesce(
                        func.sum(case((per_cust.c.order_count == 0, 1), else_=0)), 0
                    ).label("zero_order_customers"),
                )
            ).one()

            total = int(agg.total or 0)
            repeat_buyers = int(agg.repeat_buyers or 0)
            one_time_buyers = int(agg.one_time_buyers or 0)
            no_order_customers = int(agg.zero_order_customers or 0)
            active_buyers = repeat_buyers + one_time_buyers

            return ok_response(
                total_customers=total,
                repeat_buyers=repeat_buyers,
                one_time_buyers=one_time_buyers,
                zero_order_customers=no_order_customers,
                repeat_buyer_rate_pct=(
                    round((repeat_buyers / active_buyers) * 100, 1) if active_buyers > 0 else 0.0
                ),
            )
    except Exception as exc:
        return error_response(f"Failed to analyze repeat customers: {exc}")


class InactiveCustomersInput(BaseModel):
    inactive_days: int = Field(
        default=60,
        ge=7,
        le=730,
        description="Customers whose last order was more than N days ago (or never ordered). Default 60.",
    )
    limit: int = Field(default=20, ge=1, le=100, description="Max inactive customers to return.")


@tool(args_schema=InactiveCustomersInput)
def get_inactive_customers(inactive_days: int = 60, limit: int = 20) -> dict[str, Any]:
    """List churn-risk customers with no orders in the last N days, prioritized by past spend."""
    try:
        safe_limit = clamp_limit(limit, default=20, maximum=100)
        cutoff = days_ago(inactive_days)
        session_local = get_session_factory()
        with session_local() as db:
            rows = db.execute(
                select(
                    Customer.id,
                    Customer.full_name,
                    Customer.email,
                    Customer.segment,
                    func.count(Order.id).label("past_orders"),
                    func.coalesce(func.sum(Order.total_amount), 0).label("past_spend"),
                    func.max(Order.ordered_at).label("last_order_at"),
                )
                .outerjoin(Order, Order.customer_id == Customer.id)
                .group_by(Customer.id)
                .having(
                    or_(
                        func.max(Order.ordered_at).is_(None),
                        func.max(Order.ordered_at) < cutoff,
                    )
                )
                .order_by(desc("past_spend"))
                .limit(safe_limit)
            ).all()

            return ok_response(
                inactive_days=inactive_days,
                count=len(rows),
                customers=[
                    {
                        "id": r.id,
                        "full_name": r.full_name,
                        "email": r.email,
                        "segment": r.segment,
                        "past_orders": int(r.past_orders),
                        "past_spend": to_float(r.past_spend),
                        "last_order_at": r.last_order_at.isoformat() if r.last_order_at else None,
                    }
                    for r in rows
                ],
            )
    except Exception as exc:
        return error_response(f"Failed to load inactive customers: {exc}")


CUSTOMER_TOOLS = [
    get_top_customers,
    search_customers,
    get_customer_segment_breakdown,
    get_customer_order_history,
    get_repeat_vs_one_time_customers,
    get_inactive_customers,
]
