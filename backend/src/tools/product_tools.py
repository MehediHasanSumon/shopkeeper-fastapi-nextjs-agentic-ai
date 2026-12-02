from __future__ import annotations

import math
from typing import Any, Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, or_, select

from ..database import get_session_factory
from ..db_models import Order, OrderItem, Product
from ._helpers import (
    REVENUE_STATUSES,
    clamp_limit,
    days_ago,
    error_response,
    ok_response,
    to_float,
)


class SearchProductsInput(BaseModel):
    query: str | None = Field(
        default=None,
        max_length=120,
        description="Search substring matching product name or SKU.",
    )
    category: str | None = Field(default=None, description="Exact or partial category name.")
    brand: str | None = Field(default=None, description="Exact or partial brand name.")
    min_price: float | None = Field(default=None, ge=0, description="Minimum price filter.")
    max_price: float | None = Field(default=None, ge=0, description="Maximum price filter.")
    only_active: bool = Field(default=True, description="Filter only active products (default True).")
    limit: int = Field(default=20, ge=1, le=100, description="Max products to return.")


@tool(args_schema=SearchProductsInput)
def search_products(
    query: str | None = None,
    category: str | None = None,
    brand: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    only_active: bool = True,
    limit: int = 20,
) -> dict[str, Any]:
    """Search products catalog by name/SKU, category, brand, price range, and active flag."""
    try:
        safe_limit = clamp_limit(limit, default=20, maximum=100)
        filters = []
        if only_active:
            filters.append(Product.is_active.is_(True))
        if query:
            pattern = f"%{query.strip()}%"
            filters.append(or_(Product.name.ilike(pattern), Product.sku.ilike(pattern)))
        if category:
            filters.append(Product.category.ilike(f"%{category.strip()}%"))
        if brand:
            filters.append(Product.brand.ilike(f"%{brand.strip()}%"))
        if min_price is not None:
            filters.append(Product.price >= min_price)
        if max_price is not None:
            filters.append(Product.price <= max_price)

        session_local = get_session_factory()
        with session_local() as db:
            rows = (
                db.execute(
                    select(Product)
                    .where(*filters)
                    .order_by(Product.price.desc())
                    .limit(safe_limit)
                )
                .scalars()
                .all()
            )

            return ok_response(
                count=len(rows),
                products=[
                    {
                        "id": p.id,
                        "sku": p.sku,
                        "name": p.name,
                        "category": p.category,
                        "brand": p.brand,
                        "price": to_float(p.price),
                        "cost": to_float(p.cost),
                        "stock_qty": p.stock_qty,
                        "is_active": p.is_active,
                    }
                    for p in rows
                ],
            )
    except Exception as exc:
        return error_response(f"Failed to search products: {exc}")


class TopSellingProductsInput(BaseModel):
    metric: Literal["revenue", "quantity"] = Field(
        default="revenue",
        description="Rank products by 'revenue' or 'quantity' sold.",
    )
    category: str | None = Field(default=None, description="Optional category filter.")
    limit: int = Field(default=10, ge=1, le=50, description="Number of top products to return.")


@tool(args_schema=TopSellingProductsInput)
def get_top_selling_products(
    metric: Literal["revenue", "quantity"] = "revenue",
    category: str | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    """Get top-selling products ranked by total revenue or total units sold."""
    try:
        safe_limit = clamp_limit(limit, default=10, maximum=50)
        filters = [Order.status.in_(REVENUE_STATUSES)]
        if category:
            filters.append(Product.category.ilike(f"%{category.strip()}%"))

        sort_col = desc("revenue") if metric == "revenue" else desc("units_sold")

        session_local = get_session_factory()
        with session_local() as db:
            rows = db.execute(
                select(
                    Product.id,
                    Product.sku,
                    Product.name,
                    Product.category,
                    Product.brand,
                    Product.price,
                    Product.stock_qty,
                    func.coalesce(func.sum(OrderItem.quantity), 0).label("units_sold"),
                    func.coalesce(func.sum(OrderItem.line_total), 0).label("revenue"),
                )
                .join(OrderItem, OrderItem.product_id == Product.id)
                .join(Order, Order.id == OrderItem.order_id)
                .where(*filters)
                .group_by(Product.id)
                .order_by(sort_col)
                .limit(safe_limit)
            ).all()

            return ok_response(
                metric=metric,
                count=len(rows),
                products=[
                    {
                        "id": r.id,
                        "sku": r.sku,
                        "name": r.name,
                        "category": r.category,
                        "brand": r.brand,
                        "price": to_float(r.price),
                        "stock_qty": int(r.stock_qty),
                        "units_sold": int(r.units_sold),
                        "revenue": to_float(r.revenue),
                    }
                    for r in rows
                ],
            )
    except Exception as exc:
        return error_response(f"Failed to load top-selling products: {exc}")


class LowStockProductsInput(BaseModel):
    threshold: int = Field(
        default=15,
        ge=0,
        le=1000,
        description="Return active products with stock_qty <= threshold (default 15).",
    )
    limit: int = Field(default=25, ge=1, le=100, description="Max products to return.")


@tool(args_schema=LowStockProductsInput)
def get_low_stock_products(threshold: int = 15, limit: int = 25) -> dict[str, Any]:
    """Find active products that are out of stock or running low on inventory."""
    try:
        safe_limit = clamp_limit(limit, default=25, maximum=100)
        session_local = get_session_factory()
        with session_local() as db:
            total_low = (
                db.scalar(
                    select(func.count(Product.id)).where(
                        Product.is_active.is_(True),
                        Product.stock_qty <= threshold,
                    )
                )
                or 0
            )
            rows = (
                db.execute(
                    select(Product)
                    .where(Product.is_active.is_(True), Product.stock_qty <= threshold)
                    .order_by(Product.stock_qty.asc(), Product.id.asc())
                    .limit(safe_limit)
                )
                .scalars()
                .all()
            )

            return ok_response(
                threshold=threshold,
                total_matching=int(total_low),
                products=[
                    {
                        "id": p.id,
                        "sku": p.sku,
                        "name": p.name,
                        "category": p.category,
                        "brand": p.brand,
                        "price": to_float(p.price),
                        "stock_qty": p.stock_qty,
                        "status": "Out of Stock" if p.stock_qty == 0 else "Low Stock",
                    }
                    for p in rows
                ],
            )
    except Exception as exc:
        return error_response(f"Failed to fetch low stock products: {exc}")


class DeadStockProductsInput(BaseModel):
    min_stock: int = Field(
        default=50,
        ge=1,
        description="Minimum stock quantity to classify as tied-up inventory (default 50).",
    )
    days: int = Field(
        default=90,
        ge=7,
        le=730,
        description="Lookback window in days to check for zero sales (default 90).",
    )
    limit: int = Field(default=20, ge=1, le=100, description="Max products to return.")


@tool(args_schema=DeadStockProductsInput)
def get_dead_stock_products(min_stock: int = 50, days: int = 90, limit: int = 20) -> dict[str, Any]:
    """Identify slow-moving/dead-stock products with high inventory and zero sales in the last N days."""
    try:
        safe_limit = clamp_limit(limit, default=20, maximum=100)
        session_local = get_session_factory()
        with session_local() as db:
            sold_subq = (
                select(OrderItem.product_id)
                .join(Order, Order.id == OrderItem.order_id)
                .where(
                    Order.status.in_(REVENUE_STATUSES),
                    Order.ordered_at >= days_ago(days),
                )
                .distinct()
            )

            rows = (
                db.execute(
                    select(Product)
                    .where(
                        Product.is_active.is_(True),
                        Product.stock_qty >= min_stock,
                        Product.id.not_in(sold_subq),
                    )
                    .order_by((Product.stock_qty * Product.cost).desc())
                    .limit(safe_limit)
                )
                .scalars()
                .all()
            )

            items = [
                {
                    "id": p.id,
                    "sku": p.sku,
                    "name": p.name,
                    "category": p.category,
                    "brand": p.brand,
                    "stock_qty": p.stock_qty,
                    "unit_cost": to_float(p.cost),
                    "tied_up_capital": round(to_float(p.cost) * p.stock_qty, 2),
                }
                for p in rows
            ]

            return ok_response(
                days=days,
                min_stock=min_stock,
                count=len(items),
                total_tied_up_capital=round(sum(i["tied_up_capital"] for i in items), 2),
                products=items,
            )
    except Exception as exc:
        return error_response(f"Failed to identify dead stock products: {exc}")


class RestockRecommendationsInput(BaseModel):
    lookback_days: int = Field(
        default=90,
        ge=7,
        le=365,
        description="Days of historical sales used to compute daily sales velocity (default 90).",
    )
    target_cover_days: int = Field(
        default=60,
        ge=7,
        le=365,
        description="Target days of inventory cover after restocking (default 60).",
    )
    limit: int = Field(default=15, ge=1, le=50, description="Max restock suggestions to return.")


@tool(args_schema=RestockRecommendationsInput)
def get_restock_recommendations(
    lookback_days: int = 90,
    target_cover_days: int = 60,
    limit: int = 15,
) -> dict[str, Any]:
    """Recommend which products to reorder based on recent sales velocity and remaining stock cover days."""
    try:
        safe_limit = clamp_limit(limit, default=15, maximum=50)
        session_local = get_session_factory()
        with session_local() as db:
            rows = db.execute(
                select(
                    Product.id,
                    Product.sku,
                    Product.name,
                    Product.category,
                    Product.stock_qty,
                    Product.cost,
                    func.coalesce(func.sum(OrderItem.quantity), 0).label("units_sold"),
                )
                .join(OrderItem, OrderItem.product_id == Product.id)
                .join(Order, Order.id == OrderItem.order_id)
                .where(
                    Product.is_active.is_(True),
                    Order.status.in_(REVENUE_STATUSES),
                    Order.ordered_at >= days_ago(lookback_days),
                )
                .group_by(Product.id)
            ).all()

            recommendations = []
            for r in rows:
                units_sold = int(r.units_sold)
                if units_sold <= 0:
                    continue
                daily_velocity = units_sold / lookback_days
                days_left = round(r.stock_qty / daily_velocity, 1) if daily_velocity > 0 else 999.0
                target_units = math.ceil(daily_velocity * target_cover_days)
                reorder_qty = max(0, target_units - int(r.stock_qty))

                if reorder_qty > 0:
                    recommendations.append(
                        {
                            "id": r.id,
                            "sku": r.sku,
                            "name": r.name,
                            "category": r.category,
                            "current_stock": int(r.stock_qty),
                            "units_sold_in_period": units_sold,
                            "daily_velocity": round(daily_velocity, 3),
                            "estimated_days_left": days_left,
                            "recommended_reorder_qty": reorder_qty,
                            "estimated_reorder_cost": round(to_float(r.cost) * reorder_qty, 2),
                        }
                    )

            recommendations.sort(key=lambda item: item["estimated_days_left"])
            top_recs = recommendations[:safe_limit]

            return ok_response(
                lookback_days=lookback_days,
                target_cover_days=target_cover_days,
                count=len(top_recs),
                recommendations=top_recs,
            )
    except Exception as exc:
        return error_response(f"Failed to compute restock recommendations: {exc}")


PRODUCT_TOOLS = [
    search_products,
    get_top_selling_products,
    get_low_stock_products,
    get_dead_stock_products,
    get_restock_recommendations,
]
