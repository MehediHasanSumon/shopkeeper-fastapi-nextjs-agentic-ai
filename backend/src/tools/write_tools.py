from __future__ import annotations

from decimal import Decimal
from typing import Any, Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from ..database import get_session_factory
from ..db_models import Customer, Order, Product
from ._helpers import (
    VALID_CUSTOMER_SEGMENTS,
    VALID_ORDER_STATUSES,
    error_response,
    ok_response,
    to_float,
)


class UpdateOrderStatusInput(BaseModel):
    order_number: str = Field(..., min_length=3, max_length=32, description="Order number, e.g. 'ORD-10005'.")
    new_status: Literal[
        "Pending", "Processing", "Shipped", "Completed", "Cancelled", "Refunded"
    ] = Field(..., description=f"New order status. One of: {', '.join(VALID_ORDER_STATUSES)}.")


@tool(args_schema=UpdateOrderStatusInput)
def update_order_status(order_number: str, new_status: str) -> dict[str, Any]:
    """Update the status of an existing order in PostgreSQL and return before/after audit info."""
    try:
        normalized = order_number.strip().upper()
        session_local = get_session_factory()
        with session_local() as db:
            order = db.execute(
                select(Order).where(func.upper(Order.order_number) == normalized)
            ).scalar_one_or_none()

            if order is None:
                return error_response(f"Order '{normalized}' not found.")

            previous_status = order.status
            order.status = new_status
            db.commit()
            db.refresh(order)

            return ok_response(
                order_number=order.order_number,
                previous_status=previous_status,
                new_status=order.status,
                total_amount=to_float(order.total_amount),
            )
    except Exception as exc:
        return error_response(f"Failed to update order status: {exc}")


class UpdateProductStockInput(BaseModel):
    sku: str = Field(..., min_length=3, max_length=40, description="Product SKU, e.g. 'SKU-ELE-0001'.")
    quantity: int = Field(..., description="Stock quantity (exact value if mode='set', or positive/negative delta if mode='delta').")
    mode: Literal["set", "delta"] = Field(
        default="delta",
        description="'delta' adds/subtracts quantity from current stock; 'set' sets stock to exact quantity.",
    )


@tool(args_schema=UpdateProductStockInput)
def update_product_stock(sku: str, quantity: int, mode: Literal["set", "delta"] = "delta") -> dict[str, Any]:
    """Update a product's inventory stock quantity by SKU, preventing negative stock."""
    try:
        normalized_sku = sku.strip().upper()
        session_local = get_session_factory()
        with session_local() as db:
            product = db.execute(
                select(Product).where(func.upper(Product.sku) == normalized_sku)
            ).scalar_one_or_none()

            if product is None:
                return error_response(f"Product with SKU '{normalized_sku}' not found.")

            previous_stock = int(product.stock_qty)
            new_stock = quantity if mode == "set" else previous_stock + quantity
            if new_stock < 0:
                return error_response(
                    f"Resulting stock ({new_stock}) cannot be negative (current stock: {previous_stock})."
                )

            product.stock_qty = new_stock
            db.commit()
            db.refresh(product)

            return ok_response(
                sku=product.sku,
                name=product.name,
                mode=mode,
                previous_stock=previous_stock,
                new_stock=int(product.stock_qty),
            )
    except Exception as exc:
        return error_response(f"Failed to update product stock: {exc}")


class UpdateProductPriceInput(BaseModel):
    sku: str = Field(..., min_length=3, max_length=40, description="Product SKU, e.g. 'SKU-ELE-0001'.")
    new_price: float = Field(..., gt=0, le=1_000_000, description="New unit selling price (> 0).")


@tool(args_schema=UpdateProductPriceInput)
def update_product_price(sku: str, new_price: float) -> dict[str, Any]:
    """Update a product's selling price by SKU and report margin impact."""
    try:
        normalized_sku = sku.strip().upper()
        price_dec = Decimal(f"{new_price:.2f}")
        session_local = get_session_factory()
        with session_local() as db:
            product = db.execute(
                select(Product).where(func.upper(Product.sku) == normalized_sku)
            ).scalar_one_or_none()

            if product is None:
                return error_response(f"Product with SKU '{normalized_sku}' not found.")

            previous_price = to_float(product.price)
            product.price = price_dec
            db.commit()
            db.refresh(product)

            cost_val = to_float(product.cost)
            updated_price = to_float(product.price)
            warning = (
                "Warning: new price is below unit cost."
                if updated_price < cost_val
                else None
            )

            return ok_response(
                sku=product.sku,
                name=product.name,
                previous_price=previous_price,
                new_price=updated_price,
                unit_cost=cost_val,
                warning=warning,
            )
    except Exception as exc:
        return error_response(f"Failed to update product price: {exc}")


class CreateCustomerInput(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120, description="Customer full name.")
    email: str = Field(..., min_length=5, max_length=160, description="Unique customer email address.")
    phone: str = Field(..., min_length=5, max_length=40, description="Customer phone number.")
    city: str = Field(..., min_length=2, max_length=80, description="Customer city.")
    country: str = Field(..., min_length=2, max_length=80, description="Customer country.")
    segment: Literal["Enterprise", "SMB", "Retail", "VIP"] = Field(
        default="Retail",
        description=f"Customer segment. One of: {', '.join(VALID_CUSTOMER_SEGMENTS)}.",
    )


@tool(args_schema=CreateCustomerInput)
def create_customer(
    full_name: str,
    email: str,
    phone: str,
    city: str,
    country: str,
    segment: str = "Retail",
) -> dict[str, Any]:
    """Create a new customer record in PostgreSQL after verifying email uniqueness."""
    try:
        clean_email = email.strip().lower()
        session_local = get_session_factory()
        with session_local() as db:
            existing = db.execute(
                select(Customer.id).where(func.lower(Customer.email) == clean_email)
            ).scalar_one_or_none()
            if existing is not None:
                return error_response(f"Customer with email '{clean_email}' already exists (id={existing}).")

            customer = Customer(
                full_name=full_name.strip(),
                email=clean_email,
                phone=phone.strip(),
                city=city.strip(),
                country=country.strip(),
                segment=segment,
            )
            db.add(customer)
            db.commit()
            db.refresh(customer)

            return ok_response(
                customer={
                    "id": customer.id,
                    "full_name": customer.full_name,
                    "email": customer.email,
                    "phone": customer.phone,
                    "city": customer.city,
                    "country": customer.country,
                    "segment": customer.segment,
                    "created_at": customer.created_at.isoformat(),
                }
            )
    except Exception as exc:
        return error_response(f"Failed to create customer: {exc}")


class CreateProductInput(BaseModel):
    sku: str = Field(..., min_length=3, max_length=40, description="Unique product SKU, e.g. 'SKU-ELE-9001'.")
    name: str = Field(..., min_length=2, max_length=180, description="Product name.")
    category: str = Field(..., min_length=2, max_length=80, description="Product category.")
    brand: str = Field(..., min_length=2, max_length=80, description="Product brand.")
    price: float = Field(..., gt=0, le=1_000_000, description="Selling price (> 0).")
    cost: float = Field(..., ge=0, le=1_000_000, description="Unit cost (>= 0).")
    stock_qty: int = Field(default=0, ge=0, description="Initial inventory quantity (>= 0).")
    is_active: bool = Field(default=True, description="Whether the product is active.")


@tool(args_schema=CreateProductInput)
def create_product(
    sku: str,
    name: str,
    category: str,
    brand: str,
    price: float,
    cost: float,
    stock_qty: int = 0,
    is_active: bool = True,
) -> dict[str, Any]:
    """Create a new product in PostgreSQL after verifying SKU uniqueness."""
    try:
        clean_sku = sku.strip().upper()
        session_local = get_session_factory()
        with session_local() as db:
            existing = db.execute(
                select(Product.id).where(func.upper(Product.sku) == clean_sku)
            ).scalar_one_or_none()
            if existing is not None:
                return error_response(f"Product with SKU '{clean_sku}' already exists (id={existing}).")

            product = Product(
                sku=clean_sku,
                name=name.strip(),
                category=category.strip(),
                brand=brand.strip(),
                price=Decimal(f"{price:.2f}"),
                cost=Decimal(f"{cost:.2f}"),
                stock_qty=stock_qty,
                is_active=is_active,
            )
            db.add(product)
            db.commit()
            db.refresh(product)

            return ok_response(
                product={
                    "id": product.id,
                    "sku": product.sku,
                    "name": product.name,
                    "category": product.category,
                    "brand": product.brand,
                    "price": to_float(product.price),
                    "cost": to_float(product.cost),
                    "stock_qty": product.stock_qty,
                    "is_active": product.is_active,
                }
            )
    except Exception as exc:
        return error_response(f"Failed to create product: {exc}")


WRITE_TOOLS = [
    update_order_status,
    update_product_stock,
    update_product_price,
    create_customer,
    create_product,
]
