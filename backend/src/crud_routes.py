from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from .database import get_db
from .db_models import Customer, Order, OrderItem, Product

router = APIRouter(prefix="/api", tags=["crud"])

ORDER_STATUSES = Literal[
    "Pending", "Processing", "Shipped", "Completed", "Cancelled", "Refunded"
]
PAYMENT_METHODS = Literal["Card", "Bank Transfer", "Mobile Pay", "Invoice"]
CUSTOMER_SEGMENTS = Literal["Enterprise", "SMB", "Retail", "VIP"]


def _dec(val: Decimal | float | int | None) -> float:
    return round(float(val or 0), 2)


class BulkDeleteRequest(BaseModel):
    ids: list[int] = Field(..., min_length=1, max_length=200)


# ---------------------------------------------------------------------------
# Products Schemas & Routes
# ---------------------------------------------------------------------------


class ProductCreate(BaseModel):
    sku: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=180)
    category: str = Field(..., min_length=2, max_length=80)
    brand: str = Field(..., min_length=2, max_length=80)
    price: float = Field(..., gt=0, le=1_000_000)
    cost: float = Field(..., ge=0, le=1_000_000)
    stock_qty: int = Field(default=0, ge=0)
    is_active: bool = True


class ProductUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=2, max_length=40)
    name: str | None = Field(default=None, min_length=2, max_length=180)
    category: str | None = Field(default=None, min_length=2, max_length=80)
    brand: str | None = Field(default=None, min_length=2, max_length=80)
    price: float | None = Field(default=None, gt=0, le=1_000_000)
    cost: float | None = Field(default=None, ge=0, le=1_000_000)
    stock_qty: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


def _serialize_product(p: Product) -> dict[str, Any]:
    return {
        "id": p.id,
        "sku": p.sku,
        "name": p.name,
        "category": p.category,
        "brand": p.brand,
        "price": _dec(p.price),
        "cost": _dec(p.cost),
        "stock_qty": p.stock_qty,
        "is_active": p.is_active,
        "created_at": p.created_at.isoformat(),
    }


@router.get("/products")
def list_products(
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    filters = []
    if q and q.strip():
        pat = f"%{q.strip()}%"
        filters.append(
            or_(
                Product.name.ilike(pat),
                Product.sku.ilike(pat),
                Product.brand.ilike(pat),
            )
        )
    if category and category.strip() and category != "All":
        filters.append(Product.category == category.strip())
    if is_active is not None:
        filters.append(Product.is_active.is_(is_active))

    total = db.scalar(select(func.count(Product.id)).where(*filters)) or 0
    rows = (
        db.execute(
            select(Product)
            .where(*filters)
            .order_by(Product.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )
    categories = [
        c
        for c in db.execute(select(Product.category).distinct().order_by(Product.category)).scalars().all()
        if c
    ]
    return {
        "items": [_serialize_product(p) for p in rows],
        "total": int(total),
        "page": page,
        "page_size": page_size,
        "categories": categories,
    }


@router.post("/products", status_code=201)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)) -> dict[str, Any]:
    clean_sku = payload.sku.strip().upper()
    exists = db.execute(
        select(Product.id).where(func.upper(Product.sku) == clean_sku)
    ).scalar_one_or_none()
    if exists is not None:
        raise HTTPException(status_code=409, detail=f"SKU '{clean_sku}' already exists.")

    product = Product(
        sku=clean_sku,
        name=payload.name.strip(),
        category=payload.category.strip(),
        brand=payload.brand.strip(),
        price=Decimal(f"{payload.price:.2f}"),
        cost=Decimal(f"{payload.cost:.2f}"),
        stock_qty=payload.stock_qty,
        is_active=payload.is_active,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return _serialize_product(product)


@router.put("/products/{product_id}")
def update_product(
    product_id: int, payload: ProductUpdate, db: Session = Depends(get_db)
) -> dict[str, Any]:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found.")

    if payload.sku is not None:
        clean_sku = payload.sku.strip().upper()
        dup = db.execute(
            select(Product.id).where(
                func.upper(Product.sku) == clean_sku, Product.id != product_id
            )
        ).scalar_one_or_none()
        if dup is not None:
            raise HTTPException(status_code=409, detail=f"SKU '{clean_sku}' already exists.")
        product.sku = clean_sku

    if payload.name is not None:
        product.name = payload.name.strip()
    if payload.category is not None:
        product.category = payload.category.strip()
    if payload.brand is not None:
        product.brand = payload.brand.strip()
    if payload.price is not None:
        product.price = Decimal(f"{payload.price:.2f}")
    if payload.cost is not None:
        product.cost = Decimal(f"{payload.cost:.2f}")
    if payload.stock_qty is not None:
        product.stock_qty = payload.stock_qty
    if payload.is_active is not None:
        product.is_active = payload.is_active

    db.commit()
    db.refresh(product)
    return _serialize_product(product)


@router.delete("/products/{product_id}")
def delete_product(product_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found.")

    try:
        db.delete(product)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Cannot delete this product because it is referenced in existing orders.",
        ) from exc

    return {"deleted": True, "id": product_id}


@router.post("/products/bulk-delete")
def bulk_delete_products(
    payload: BulkDeleteRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    unique_ids = list(dict.fromkeys(payload.ids))
    existing_ids = set(
        db.execute(select(Product.id).where(Product.id.in_(unique_ids))).scalars().all()
    )
    referenced_ids = set(
        db.execute(
            select(OrderItem.product_id)
            .where(OrderItem.product_id.in_(existing_ids))
            .distinct()
        )
        .scalars()
        .all()
    ) if existing_ids else set()

    deletable_ids = [pid for pid in unique_ids if pid in existing_ids and pid not in referenced_ids]
    skipped_ids = [pid for pid in unique_ids if pid in referenced_ids]

    if deletable_ids:
        db.execute(delete(Product).where(Product.id.in_(deletable_ids)))
        db.commit()

    return {
        "deleted_count": len(deletable_ids),
        "deleted_ids": deletable_ids,
        "skipped_count": len(skipped_ids),
        "skipped_ids": skipped_ids,
        "message": (
            f"Deleted {len(deletable_ids)} product(s). "
            f"Skipped {len(skipped_ids)} product(s) linked to existing orders."
            if skipped_ids
            else f"Deleted {len(deletable_ids)} product(s)."
        ),
    }


# ---------------------------------------------------------------------------
# Customers Schemas & Routes
# ---------------------------------------------------------------------------


class CustomerCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=160)
    phone: str = Field(..., min_length=5, max_length=40)
    city: str = Field(..., min_length=2, max_length=80)
    country: str = Field(..., min_length=2, max_length=80)
    segment: CUSTOMER_SEGMENTS = "Retail"


class CustomerUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    email: str | None = Field(default=None, min_length=5, max_length=160)
    phone: str | None = Field(default=None, min_length=5, max_length=40)
    city: str | None = Field(default=None, min_length=2, max_length=80)
    country: str | None = Field(default=None, min_length=2, max_length=80)
    segment: CUSTOMER_SEGMENTS | None = None


def _serialize_customer(c: Customer) -> dict[str, Any]:
    return {
        "id": c.id,
        "full_name": c.full_name,
        "email": c.email,
        "phone": c.phone,
        "city": c.city,
        "country": c.country,
        "segment": c.segment,
        "created_at": c.created_at.isoformat(),
    }


@router.get("/customers")
def list_customers(
    q: str | None = Query(default=None),
    segment: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    filters = []
    if q and q.strip():
        pat = f"%{q.strip()}%"
        filters.append(
            or_(
                Customer.full_name.ilike(pat),
                Customer.email.ilike(pat),
                Customer.city.ilike(pat),
                Customer.country.ilike(pat),
            )
        )
    if segment and segment.strip() and segment != "All":
        filters.append(Customer.segment == segment.strip())

    total = db.scalar(select(func.count(Customer.id)).where(*filters)) or 0
    rows = (
        db.execute(
            select(Customer)
            .where(*filters)
            .order_by(Customer.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )
    return {
        "items": [_serialize_customer(c) for c in rows],
        "total": int(total),
        "page": page,
        "page_size": page_size,
    }


@router.post("/customers", status_code=201)
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db)) -> dict[str, Any]:
    clean_email = payload.email.strip().lower()
    exists = db.execute(
        select(Customer.id).where(func.lower(Customer.email) == clean_email)
    ).scalar_one_or_none()
    if exists is not None:
        raise HTTPException(status_code=409, detail=f"Email '{clean_email}' already exists.")

    customer = Customer(
        full_name=payload.full_name.strip(),
        email=clean_email,
        phone=payload.phone.strip(),
        city=payload.city.strip(),
        country=payload.country.strip(),
        segment=payload.segment,
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return _serialize_customer(customer)


@router.put("/customers/{customer_id}")
def update_customer(
    customer_id: int, payload: CustomerUpdate, db: Session = Depends(get_db)
) -> dict[str, Any]:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found.")

    if payload.email is not None:
        clean_email = payload.email.strip().lower()
        dup = db.execute(
            select(Customer.id).where(
                func.lower(Customer.email) == clean_email, Customer.id != customer_id
            )
        ).scalar_one_or_none()
        if dup is not None:
            raise HTTPException(status_code=409, detail=f"Email '{clean_email}' already exists.")
        customer.email = clean_email

    if payload.full_name is not None:
        customer.full_name = payload.full_name.strip()
    if payload.phone is not None:
        customer.phone = payload.phone.strip()
    if payload.city is not None:
        customer.city = payload.city.strip()
    if payload.country is not None:
        customer.country = payload.country.strip()
    if payload.segment is not None:
        customer.segment = payload.segment

    db.commit()
    db.refresh(customer)
    return _serialize_customer(customer)


@router.delete("/customers/{customer_id}")
def delete_customer(customer_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found.")

    try:
        db.delete(customer)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Cannot delete this customer because they have existing orders.",
        ) from exc

    return {"deleted": True, "id": customer_id}


@router.post("/customers/bulk-delete")
def bulk_delete_customers(
    payload: BulkDeleteRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    unique_ids = list(dict.fromkeys(payload.ids))
    existing_ids = set(
        db.execute(select(Customer.id).where(Customer.id.in_(unique_ids))).scalars().all()
    )
    referenced_ids = set(
        db.execute(
            select(Order.customer_id)
            .where(Order.customer_id.in_(existing_ids))
            .distinct()
        )
        .scalars()
        .all()
    ) if existing_ids else set()

    deletable_ids = [cid for cid in unique_ids if cid in existing_ids and cid not in referenced_ids]
    skipped_ids = [cid for cid in unique_ids if cid in referenced_ids]

    if deletable_ids:
        db.execute(delete(Customer).where(Customer.id.in_(deletable_ids)))
        db.commit()

    return {
        "deleted_count": len(deletable_ids),
        "deleted_ids": deletable_ids,
        "skipped_count": len(skipped_ids),
        "skipped_ids": skipped_ids,
        "message": (
            f"Deleted {len(deletable_ids)} customer(s). "
            f"Skipped {len(skipped_ids)} customer(s) with existing orders."
            if skipped_ids
            else f"Deleted {len(deletable_ids)} customer(s)."
        ),
    }


# ---------------------------------------------------------------------------
# Orders Schemas & Routes
# ---------------------------------------------------------------------------


class OrderItemPayload(BaseModel):
    product_id: int = Field(..., ge=1)
    quantity: int = Field(..., ge=1, le=1000)


class OrderCreate(BaseModel):
    customer_id: int = Field(..., ge=1)
    status: ORDER_STATUSES = "Pending"
    payment_method: PAYMENT_METHODS = "Card"
    discount_amount: float = Field(default=0.0, ge=0)
    items: list[OrderItemPayload] = Field(..., min_length=1, max_length=30)


class OrderUpdate(BaseModel):
    customer_id: int | None = Field(default=None, ge=1)
    status: ORDER_STATUSES | None = None
    payment_method: PAYMENT_METHODS | None = None
    discount_amount: float | None = Field(default=None, ge=0)
    items: list[OrderItemPayload] | None = Field(default=None, min_length=1, max_length=30)


def _serialize_order(o: Order) -> dict[str, Any]:
    return {
        "id": o.id,
        "order_number": o.order_number,
        "customer_id": o.customer_id,
        "customer_name": o.customer.full_name if o.customer else "Unknown",
        "customer_email": o.customer.email if o.customer else "",
        "status": o.status,
        "payment_method": o.payment_method,
        "subtotal": _dec(o.subtotal),
        "discount_amount": _dec(o.discount_amount),
        "total_amount": _dec(o.total_amount),
        "ordered_at": o.ordered_at.isoformat(),
        "items": [
            {
                "id": item.id,
                "product_id": item.product_id,
                "sku": item.product.sku if item.product else "",
                "product_name": item.product.name if item.product else "Unknown",
                "quantity": item.quantity,
                "unit_price": _dec(item.unit_price),
                "line_total": _dec(item.line_total),
            }
            for item in o.items
        ],
    }


def _next_order_number(db: Session) -> str:
    max_id = db.scalar(select(func.max(Order.id))) or 0
    candidate = 10001 + int(max_id)
    while db.execute(
        select(Order.id).where(Order.order_number == f"ORD-{candidate}")
    ).scalar_one_or_none():
        candidate += 1
    return f"ORD-{candidate}"


@router.get("/orders")
def list_orders(
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    stmt = select(Order).join(Customer, Order.customer_id == Customer.id)
    count_stmt = select(func.count(Order.id)).join(Customer, Order.customer_id == Customer.id)

    filters = []
    if q and q.strip():
        pat = f"%{q.strip()}%"
        filters.append(
            or_(
                Order.order_number.ilike(pat),
                Customer.full_name.ilike(pat),
                Customer.email.ilike(pat),
            )
        )
    if status and status.strip() and status != "All":
        filters.append(Order.status == status.strip())

    total = db.scalar(count_stmt.where(*filters)) or 0
    rows = (
        db.execute(
            stmt.options(
                joinedload(Order.customer),
                selectinload(Order.items).joinedload(OrderItem.product),
            )
            .where(*filters)
            .order_by(Order.ordered_at.desc(), Order.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )
    return {
        "items": [_serialize_order(o) for o in rows],
        "total": int(total),
        "page": page,
        "page_size": page_size,
    }


@router.post("/orders", status_code=201)
def create_order(payload: OrderCreate, db: Session = Depends(get_db)) -> dict[str, Any]:
    customer = db.get(Customer, payload.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Selected customer not found.")

    product_ids = list({item_in.product_id for item_in in payload.items})
    products_by_id = {
        p.id: p
        for p in db.execute(select(Product).where(Product.id.in_(product_ids)))
        .scalars()
        .all()
    }

    order_items: list[OrderItem] = []
    subtotal = Decimal("0.00")
    for item_in in payload.items:
        product = products_by_id.get(item_in.product_id)
        if product is None:
            raise HTTPException(
                status_code=404, detail=f"Product #{item_in.product_id} not found."
            )
        unit_price = product.price
        line_total = (unit_price * item_in.quantity).quantize(Decimal("0.01"))
        subtotal += line_total
        order_items.append(
            OrderItem(
                product_id=product.id,
                quantity=item_in.quantity,
                unit_price=unit_price,
                line_total=line_total,
            )
        )

    discount = min(Decimal(f"{payload.discount_amount:.2f}"), subtotal)
    total_amount = (subtotal - discount).quantize(Decimal("0.01"))

    order = Order(
        order_number=_next_order_number(db),
        customer_id=customer.id,
        status=payload.status,
        payment_method=payload.payment_method,
        subtotal=subtotal,
        discount_amount=discount,
        total_amount=total_amount,
        ordered_at=datetime.now(timezone.utc),
        items=order_items,
    )
    db.add(order)
    db.commit()

    loaded = (
        db.execute(
            select(Order)
            .options(
                joinedload(Order.customer),
                joinedload(Order.items).joinedload(OrderItem.product),
            )
            .where(Order.id == order.id)
        )
        .unique()
        .scalar_one()
    )
    return _serialize_order(loaded)


@router.put("/orders/{order_id}")
def update_order(
    order_id: int, payload: OrderUpdate, db: Session = Depends(get_db)
) -> dict[str, Any]:
    order = (
        db.execute(
            select(Order)
            .options(
                joinedload(Order.customer),
                joinedload(Order.items).joinedload(OrderItem.product),
            )
            .where(Order.id == order_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found.")

    if payload.customer_id is not None:
        customer = db.get(Customer, payload.customer_id)
        if customer is None:
            raise HTTPException(status_code=404, detail="Selected customer not found.")
        order.customer_id = customer.id

    if payload.status is not None:
        order.status = payload.status
    if payload.payment_method is not None:
        order.payment_method = payload.payment_method

    if payload.items is not None:
        product_ids = list({item_in.product_id for item_in in payload.items})
        products_by_id = {
            p.id: p
            for p in db.execute(select(Product).where(Product.id.in_(product_ids)))
            .scalars()
            .all()
        }
        order.items.clear()
        subtotal = Decimal("0.00")
        for item_in in payload.items:
            product = products_by_id.get(item_in.product_id)
            if product is None:
                raise HTTPException(
                    status_code=404, detail=f"Product #{item_in.product_id} not found."
                )
            unit_price = product.price
            line_total = (unit_price * item_in.quantity).quantize(Decimal("0.01"))
            subtotal += line_total
            order.items.append(
                OrderItem(
                    product_id=product.id,
                    quantity=item_in.quantity,
                    unit_price=unit_price,
                    line_total=line_total,
                )
            )
        order.subtotal = subtotal

    if payload.discount_amount is not None:
        order.discount_amount = min(
            Decimal(f"{payload.discount_amount:.2f}"), order.subtotal
        )

    order.total_amount = (order.subtotal - order.discount_amount).quantize(Decimal("0.01"))
    db.commit()

    reloaded = (
        db.execute(
            select(Order)
            .options(
                joinedload(Order.customer),
                joinedload(Order.items).joinedload(OrderItem.product),
            )
            .where(Order.id == order_id)
        )
        .unique()
        .scalar_one()
    )
    return _serialize_order(reloaded)


@router.delete("/orders/{order_id}")
def delete_order(order_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found.")
    db.delete(order)
    db.commit()
    return {"deleted": True, "id": order_id}


@router.post("/orders/bulk-delete")
def bulk_delete_orders(
    payload: BulkDeleteRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    unique_ids = list(dict.fromkeys(payload.ids))
    deleted_ids = list(
        db.execute(
            delete(Order).where(Order.id.in_(unique_ids)).returning(Order.id)
        )
        .scalars()
        .all()
    )
    db.commit()
    return {
        "deleted_count": len(deleted_ids),
        "deleted_ids": deleted_ids,
        "skipped_count": 0,
        "skipped_ids": [],
        "message": f"Deleted {len(deleted_ids)} order(s).",
    }
