from __future__ import annotations

import argparse
import random
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from faker import Faker
from sqlalchemy import func, select, text

from src.database import check_db_connection, get_engine, get_session_factory, init_db
from src.db_models import Customer, Order, OrderItem, Product

NUM_CUSTOMERS = 100
NUM_PRODUCTS = 500
NUM_ORDERS = 200

SEGMENTS = ["Enterprise", "SMB", "Retail", "VIP"]
SEGMENT_WEIGHTS = [0.15, 0.30, 0.45, 0.10]

CATEGORIES: dict[str, list[str]] = {
    "Electronics": [
        "Wireless Mouse",
        "Mechanical Keyboard",
        "USB-C Hub",
        "4K Monitor",
        "Laptop Stand",
        "Webcam Pro",
        "Power Bank",
        "SSD Drive",
    ],
    "Audio": [
        "Noise Cancelling Headphones",
        "Studio Microphone",
        "Bluetooth Speaker",
        "Wireless Earbuds",
        "Audio Interface",
        "Desktop Soundbar",
    ],
    "Home & Kitchen": [
        "Espresso Maker",
        "Air Fryer",
        "Electric Kettle",
        "Smart Lamp",
        "Vacuum Cleaner",
        "Blender Pro",
    ],
    "Apparel": [
        "Cotton Hoodie",
        "Running Jacket",
        "Denim Shirt",
        "Travel Backpack",
        "Merino Sweater",
        "Everyday Sneakers",
    ],
    "Fitness": [
        "Yoga Mat",
        "Adjustable Dumbbell",
        "Resistance Bands",
        "Smart Jump Rope",
        "Foam Roller",
        "Hydration Bottle",
    ],
    "Office": [
        "Ergonomic Chair",
        "Standing Desk",
        "Desk Organizer",
        "Monitor Arm",
        "LED Desk Bar",
        "Notebook Set",
    ],
    "Gaming": [
        "Gaming Headset",
        "RGB Mousepad",
        "Wireless Controller",
        "Capture Card",
        "Gaming Keyboard",
        "Streaming Light",
    ],
    "Accessories": [
        "Leather Sleeve",
        "MagSafe Charger",
        "Cable Organizer",
        "Phone Tripod",
        "Travel Adapter",
        "Screen Cleaning Kit",
    ],
}

BRANDS = [
    "NordicTech",
    "Kestrel",
    "AeroPeak",
    "Veloce",
    "Lumix",
    "Zenith",
    "Solis",
    "Vertex",
    "Crestline",
    "Orion",
    "Monolith",
    "PulseGear",
]

ADJECTIVES = [
    "Pro",
    "Ultra",
    "Air",
    "Core",
    "Lite",
    "Max",
    "Studio",
    "Compact",
    "Essential",
    "Prime",
    "Plus",
    "Series II",
]

ORDER_STATUSES = [
    "Completed",
    "Completed",
    "Completed",
    "Shipped",
    "Processing",
    "Pending",
    "Cancelled",
    "Refunded",
]
PAYMENT_METHODS = ["Card", "Bank Transfer", "Mobile Pay", "Invoice"]


def seed_database(reset: bool = False) -> None:
    check_db_connection()
    init_db()

    session_local = get_session_factory()
    rng = random.Random(42)
    fake = Faker()
    Faker.seed(42)

    with session_local() as db:
        if reset:
            db.execute(
                text(
                    "TRUNCATE TABLE order_items, orders, products, customers "
                    "RESTART IDENTITY CASCADE"
                )
            )
            db.commit()
            print("Cleared existing tables (--reset).")

        existing_customers = db.scalar(select(func.count(Customer.id))) or 0
        existing_products = db.scalar(select(func.count(Product.id))) or 0
        existing_orders = db.scalar(select(func.count(Order.id))) or 0

        if existing_customers or existing_products or existing_orders:
            print(
                f"Database already has data "
                f"(customers={existing_customers}, products={existing_products}, orders={existing_orders})."
            )
            print("Run with --reset to truncate and re-seed fresh data.")
            return

        now = datetime.now(timezone.utc)

        # 1. Seed 100 Customers
        customers: list[Customer] = []
        used_emails: set[str] = set()
        for idx in range(1, NUM_CUSTOMERS + 1):
            full_name = fake.name()
            base_email = f"{full_name.lower().replace(' ', '.').replace("'", '')}.{idx}@example.com"
            while base_email in used_emails:
                base_email = f"customer.{idx}.{rng.randint(100, 999)}@example.com"
            used_emails.add(base_email)

            customers.append(
                Customer(
                    full_name=full_name,
                    email=base_email,
                    phone=fake.numerify("+880-1###-######"),
                    city=fake.city(),
                    country=fake.country()[:80],
                    segment=rng.choices(SEGMENTS, weights=SEGMENT_WEIGHTS, k=1)[0],
                    created_at=now - timedelta(days=rng.randint(10, 365)),
                )
            )
        db.add_all(customers)
        db.flush()

        # 2. Seed 500 Products
        category_names = list(CATEGORIES.keys())
        products: list[Product] = []
        for idx in range(1, NUM_PRODUCTS + 1):
            category = rng.choice(category_names)
            base_item = rng.choice(CATEGORIES[category])
            brand = rng.choice(BRANDS)
            adj = rng.choice(ADJECTIVES)
            price_val = round(rng.uniform(12.0, 980.0), 2)
            cost_val = round(price_val * rng.uniform(0.45, 0.72), 2)

            products.append(
                Product(
                    sku=f"SKU-{category[:3].upper()}-{idx:04d}",
                    name=f"{brand} {base_item} {adj} #{idx}",
                    category=category,
                    brand=brand,
                    price=Decimal(f"{price_val:.2f}"),
                    cost=Decimal(f"{cost_val:.2f}"),
                    stock_qty=rng.randint(0, 250),
                    is_active=rng.random() > 0.06,
                    created_at=now - timedelta(days=rng.randint(1, 300)),
                )
            )
        db.add_all(products)
        db.flush()

        # 3. Seed 200 Orders + Order Items
        orders: list[Order] = []
        total_items_count = 0
        for idx in range(1, NUM_ORDERS + 1):
            customer = rng.choice(customers)
            status = rng.choice(ORDER_STATUSES)
            payment_method = rng.choice(PAYMENT_METHODS)
            ordered_at = now - timedelta(
                days=rng.randint(0, 180),
                hours=rng.randint(0, 23),
                minutes=rng.randint(0, 59),
            )

            picked_products = rng.sample(products, k=rng.randint(1, 4))
            order_items: list[OrderItem] = []
            subtotal = Decimal("0.00")

            for prod in picked_products:
                qty = rng.randint(1, 5)
                unit_price = prod.price
                line_total = (unit_price * qty).quantize(Decimal("0.01"))
                subtotal += line_total
                order_items.append(
                    OrderItem(
                        product_id=prod.id,
                        quantity=qty,
                        unit_price=unit_price,
                        line_total=line_total,
                    )
                )
                total_items_count += 1

            discount_rate = Decimal(str(rng.choice([0, 0, 0, 0.05, 0.10, 0.15])))
            discount_amount = (subtotal * discount_rate).quantize(Decimal("0.01"))
            total_amount = (subtotal - discount_amount).quantize(Decimal("0.01"))

            order = Order(
                order_number=f"ORD-{10000 + idx}",
                customer_id=customer.id,
                status=status,
                payment_method=payment_method,
                subtotal=subtotal,
                discount_amount=discount_amount,
                total_amount=total_amount,
                ordered_at=ordered_at,
                items=order_items,
            )
            orders.append(order)

        db.add_all(orders)
        db.commit()

        print("PostgreSQL seed completed successfully!")
        print(f"  - customers   : {NUM_CUSTOMERS}")
        print(f"  - products    : {NUM_PRODUCTS}")
        print(f"  - orders      : {NUM_ORDERS}")
        print(f"  - order_items : {total_items_count}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed PostgreSQL database for PulseAI.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Truncate existing tables before seeding fresh data.",
    )
    args = parser.parse_args()

    try:
        seed_database(reset=args.reset)
    except Exception as exc:
        print(f"SEED FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
    finally:
        try:
            get_engine().dispose()
        except Exception:
            pass


if __name__ == "__main__":
    main()
