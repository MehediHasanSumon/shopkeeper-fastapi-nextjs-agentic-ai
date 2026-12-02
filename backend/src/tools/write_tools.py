from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update

from ..database import get_session_factory
from ..db_models import Customer, Order, OrderItem, Product
from ._helpers import (
    VALID_CUSTOMER_SEGMENTS,
    VALID_ORDER_STATUSES,
    error_response,
    ok_response,
    to_float,
)

ORDER_STATUS_LITERAL = Literal[
    "Pending", "Processing", "Shipped", "Completed", "Cancelled", "Refunded"
]
PAYMENT_METHOD_LITERAL = Literal["Card", "Bank Transfer", "Mobile Pay", "Invoice"]
SEGMENT_LITERAL = Literal["Enterprise", "SMB", "Retail", "VIP"]


class UpdateOrderStatusInput(BaseModel):
    order_number: str = Field(
        ..., min_length=3, max_length=32, description="Order number, e.g. 'ORD-10005'."
    )
    new_status: ORDER_STATUS_LITERAL = Field(
        ..., description=f"New order status. One of: {', '.join(VALID_ORDER_STATUSES)}."
    )


@tool(args_schema=UpdateOrderStatusInput)
def update_order_status(order_number: str, new_status: str) -> dict[str, Any]:
    """Update the status of a single order (e.g. Pending -> Shipped/Completed/Cancelled) and return before/after audit info."""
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


class BulkUpdateOrderStatusInput(BaseModel):
    order_numbers: list[str] = Field(
        ...,
        min_length=1,
        max_length=50,
        description="List of order numbers to update in one batch, e.g. ['ORD-10001', 'ORD-10002'].",
    )
    new_status: ORDER_STATUS_LITERAL = Field(
        ..., description=f"Target status for all listed orders. One of: {', '.join(VALID_ORDER_STATUSES)}."
    )


@tool(args_schema=BulkUpdateOrderStatusInput)
def bulk_update_order_status(order_numbers: list[str], new_status: str) -> dict[str, Any]:
    """Update status for multiple orders at once in a single optimized database query."""
    try:
        normalized = list(dict.fromkeys(num.strip().upper() for num in order_numbers if num.strip()))
        if not normalized:
            return error_response("Provide at least one valid order number.")

        session_local = get_session_factory()
        with session_local() as db:
            updated_numbers = list(
                db.execute(
                    update(Order)
                    .where(func.upper(Order.order_number).in_(normalized))
                    .values(status=new_status)
                    .returning(Order.order_number)
                )
                .scalars()
                .all()
            )
            db.commit()

            found_set = {n.upper() for n in updated_numbers}
            not_found = [n for n in normalized if n not in found_set]

            return ok_response(
                updated_count=len(updated_numbers),
                updated_orders=updated_numbers,
                not_found_orders=not_found,
                new_status=new_status,
            )
    except Exception as exc:
        return error_response(f"Failed to bulk update order status: {exc}")


class UpdateProductInput(BaseModel):
    sku: str | None = Field(default=None, min_length=2, max_length=40, description="Product SKU, e.g. 'SKU-ELE-0001'.")
    product_id: int | None = Field(default=None, ge=1, description="Product numeric ID (alternative to SKU).")
    name: str | None = Field(default=None, min_length=2, max_length=180, description="Updated product name.")
    category: str | None = Field(default=None, min_length=2, max_length=80, description="Updated category.")
    brand: str | None = Field(default=None, min_length=2, max_length=80, description="Updated brand.")
    price: float | None = Field(default=None, gt=0, le=1_000_000, description="Updated selling price (> 0).")
    cost: float | None = Field(default=None, ge=0, le=1_000_000, description="Updated unit cost (>= 0).")
    stock_qty: int | None = Field(default=None, ge=0, description="Updated exact stock quantity (>= 0).")
    is_active: bool | None = Field(default=None, description="Set product active or inactive.")


@tool(args_schema=UpdateProductInput)
def update_product(
    sku: str | None = None,
    product_id: int | None = None,
    name: str | None = None,
    category: str | None = None,
    brand: str | None = None,
    price: float | None = None,
    cost: float | None = None,
    stock_qty: int | None = None,
    is_active: bool | None = None,
) -> dict[str, Any]:
    """Update one or more fields (name, category, brand, price, cost, stock_qty, is_active) of an existing product by SKU or ID."""
    try:
        if not sku and product_id is None:
            return error_response("Provide either sku or product_id to identify the product.")

        session_local = get_session_factory()
        with session_local() as db:
            if product_id is not None:
                product = db.get(Product, product_id)
            else:
                product = db.execute(
                    select(Product).where(func.upper(Product.sku) == sku.strip().upper())
                ).scalar_one_or_none()

            if product is None:
                return error_response("Matching product not found.")

            changes: dict[str, dict[str, Any]] = {}
            if name is not None:
                changes["name"] = {"old": product.name, "new": name.strip()}
                product.name = name.strip()
            if category is not None:
                changes["category"] = {"old": product.category, "new": category.strip()}
                product.category = category.strip()
            if brand is not None:
                changes["brand"] = {"old": product.brand, "new": brand.strip()}
                product.brand = brand.strip()
            if price is not None:
                changes["price"] = {"old": to_float(product.price), "new": round(price, 2)}
                product.price = Decimal(f"{price:.2f}")
            if cost is not None:
                changes["cost"] = {"old": to_float(product.cost), "new": round(cost, 2)}
                product.cost = Decimal(f"{cost:.2f}")
            if stock_qty is not None:
                changes["stock_qty"] = {"old": int(product.stock_qty), "new": int(stock_qty)}
                product.stock_qty = int(stock_qty)
            if is_active is not None:
                changes["is_active"] = {"old": bool(product.is_active), "new": bool(is_active)}
                product.is_active = bool(is_active)

            if not changes:
                return error_response("No fields provided to update.")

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
                },
                changes=changes,
            )
    except Exception as exc:
        return error_response(f"Failed to update product: {exc}")


class UpdateProductStockInput(BaseModel):
    sku: str = Field(..., min_length=3, max_length=40, description="Product SKU, e.g. 'SKU-ELE-0001'.")
    quantity: int = Field(
        ...,
        description="Stock quantity (exact value if mode='set', or positive/negative delta if mode='delta').",
    )
    mode: Literal["set", "delta"] = Field(
        default="delta",
        description="'delta' adds/subtracts quantity from current stock; 'set' sets stock to exact quantity.",
    )


@tool(args_schema=UpdateProductStockInput)
def update_product_stock(
    sku: str, quantity: int, mode: Literal["set", "delta"] = "delta"
) -> dict[str, Any]:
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


class ToggleProductActiveInput(BaseModel):
    sku: str = Field(..., min_length=2, max_length=40, description="Product SKU.")
    is_active: bool = Field(..., description="True to activate product, False to deactivate.")


@tool(args_schema=ToggleProductActiveInput)
def toggle_product_active(sku: str, is_active: bool) -> dict[str, Any]:
    """Activate or deactivate a product in the catalog by SKU."""
    try:
        normalized_sku = sku.strip().upper()
        session_local = get_session_factory()
        with session_local() as db:
            product = db.execute(
                select(Product).where(func.upper(Product.sku) == normalized_sku)
            ).scalar_one_or_none()

            if product is None:
                return error_response(f"Product with SKU '{normalized_sku}' not found.")

            previous = bool(product.is_active)
            product.is_active = bool(is_active)
            db.commit()
            db.refresh(product)

            return ok_response(
                sku=product.sku,
                name=product.name,
                previous_active=previous,
                is_active=bool(product.is_active),
            )
    except Exception as exc:
        return error_response(f"Failed to update product active status: {exc}")


class UpdateCustomerInput(BaseModel):
    customer_id: int | None = Field(default=None, ge=1, description="Customer numeric ID.")
    email: str | None = Field(default=None, description="Current customer email (used for lookup if customer_id is omitted).")
    new_full_name: str | None = Field(default=None, min_length=2, max_length=120)
    new_email: str | None = Field(default=None, min_length=5, max_length=160)
    new_phone: str | None = Field(default=None, min_length=5, max_length=40)
    new_city: str | None = Field(default=None, min_length=2, max_length=80)
    new_country: str | None = Field(default=None, min_length=2, max_length=80)
    new_segment: SEGMENT_LITERAL | None = Field(
        default=None, description=f"Updated segment: {', '.join(VALID_CUSTOMER_SEGMENTS)}."
    )


@tool(args_schema=UpdateCustomerInput)
def update_customer(
    customer_id: int | None = None,
    email: str | None = None,
    new_full_name: str | None = None,
    new_email: str | None = None,
    new_phone: str | None = None,
    new_city: str | None = None,
    new_country: str | None = None,
    new_segment: str | None = None,
) -> dict[str, Any]:
    """Update an existing customer's profile or segment by customer_id or email."""
    try:
        if customer_id is None and not email:
            return error_response("Provide customer_id or email to identify the customer.")

        session_local = get_session_factory()
        with session_local() as db:
            if customer_id is not None:
                customer = db.get(Customer, customer_id)
            else:
                customer = db.execute(
                    select(Customer).where(func.lower(Customer.email) == email.strip().lower())
                ).scalar_one_or_none()

            if customer is None:
                return error_response("Matching customer not found.")

            if new_email is not None:
                clean_email = new_email.strip().lower()
                dup = db.execute(
                    select(Customer.id).where(
                        func.lower(Customer.email) == clean_email, Customer.id != customer.id
                    )
                ).scalar_one_or_none()
                if dup is not None:
                    return error_response(f"Email '{clean_email}' is already used by another customer.")
                customer.email = clean_email

            if new_full_name is not None:
                customer.full_name = new_full_name.strip()
            if new_phone is not None:
                customer.phone = new_phone.strip()
            if new_city is not None:
                customer.city = new_city.strip()
            if new_country is not None:
                customer.country = new_country.strip()
            if new_segment is not None:
                customer.segment = new_segment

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
                }
            )
    except Exception as exc:
        return error_response(f"Failed to update customer: {exc}")


class CreateCustomerInput(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120, description="Customer full name.")
    email: str = Field(..., min_length=5, max_length=160, description="Unique customer email address.")
    phone: str = Field(..., min_length=5, max_length=40, description="Customer phone number.")
    city: str = Field(..., min_length=2, max_length=80, description="Customer city.")
    country: str = Field(..., min_length=2, max_length=80, description="Customer country.")
    segment: SEGMENT_LITERAL = Field(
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
    """Create a new customer record after verifying email uniqueness."""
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
    """Create a new product after verifying SKU uniqueness."""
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


class CreateOrderItemInput(BaseModel):
    sku: str = Field(..., min_length=2, max_length=40, description="Product SKU.")
    quantity: int = Field(..., ge=1, le=500, description="Quantity ordered.")


class CreateOrderInput(BaseModel):
    customer_email: str | None = Field(default=None, description="Customer email address.")
    customer_id: int | None = Field(default=None, ge=1, description="Customer ID (alternative to email).")
    items: list[CreateOrderItemInput] = Field(..., min_length=1, max_length=25, description="List of items (sku + quantity).")
    status: ORDER_STATUS_LITERAL = Field(default="Pending")
    payment_method: PAYMENT_METHOD_LITERAL = Field(default="Card")
    discount_amount: float = Field(default=0.0, ge=0)


@tool(args_schema=CreateOrderInput)
def create_order(
    items: list[CreateOrderItemInput],
    customer_email: str | None = None,
    customer_id: int | None = None,
    status: str = "Pending",
    payment_method: str = "Card",
    discount_amount: float = 0.0,
) -> dict[str, Any]:
    """Create a new order for an existing customer with one or more products by SKU (single bulk product lookup, zero N+1)."""
    try:
        if customer_id is None and not customer_email:
            return error_response("Provide customer_id or customer_email.")

        session_local = get_session_factory()
        with session_local() as db:
            if customer_id is not None:
                customer = db.get(Customer, customer_id)
            else:
                customer = db.execute(
                    select(Customer).where(func.lower(Customer.email) == customer_email.strip().lower())
                ).scalar_one_or_none()

            if customer is None:
                return error_response("Customer not found.")

            skus = list({it.sku.strip().upper() for it in items})
            products = (
                db.execute(select(Product).where(func.upper(Product.sku).in_(skus)))
                .scalars()
                .all()
            )
            by_sku = {p.sku.upper(): p for p in products}

            order_items: list[OrderItem] = []
            subtotal = Decimal("0.00")
            for it in items:
                key = it.sku.strip().upper()
                prod = by_sku.get(key)
                if prod is None:
                    return error_response(f"Product SKU '{key}' not found.")
                line_total = (prod.price * it.quantity).quantize(Decimal("0.01"))
                subtotal += line_total
                order_items.append(
                    OrderItem(
                        product_id=prod.id,
                        quantity=it.quantity,
                        unit_price=prod.price,
                        line_total=line_total,
                    )
                )

            max_id = db.scalar(select(func.max(Order.id))) or 0
            order_number = f"ORD-{10001 + int(max_id)}"
            discount = min(Decimal(f"{discount_amount:.2f}"), subtotal)
            total_amount = (subtotal - discount).quantize(Decimal("0.01"))

            order = Order(
                order_number=order_number,
                customer_id=customer.id,
                status=status,
                payment_method=payment_method,
                subtotal=subtotal,
                discount_amount=discount,
                total_amount=total_amount,
                ordered_at=datetime.now(timezone.utc),
                items=order_items,
            )
            db.add(order)
            db.commit()
            db.refresh(order)

            return ok_response(
                order={
                    "id": order.id,
                    "order_number": order.order_number,
                    "customer_name": customer.full_name,
                    "status": order.status,
                    "payment_method": order.payment_method,
                    "subtotal": to_float(order.subtotal),
                    "discount_amount": to_float(order.discount_amount),
                    "total_amount": to_float(order.total_amount),
                    "item_count": len(order_items),
                }
            )
    except Exception as exc:
        return error_response(f"Failed to create order: {exc}")


WRITE_TOOLS = [
    update_order_status,
    bulk_update_order_status,
    update_product,
    update_product_stock,
    update_product_price,
    toggle_product_active,
    update_customer,
    create_customer,
    create_product,
    create_order,
]
