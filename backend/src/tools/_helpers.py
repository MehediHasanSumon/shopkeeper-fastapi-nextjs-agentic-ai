from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

VALID_ORDER_STATUSES = (
    "Pending",
    "Processing",
    "Shipped",
    "Completed",
    "Cancelled",
    "Refunded",
)

REVENUE_STATUSES = ("Completed", "Shipped")

VALID_CUSTOMER_SEGMENTS = ("Enterprise", "SMB", "Retail", "VIP")

FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b("
    r"insert|update|delete|drop|alter|truncate|create|replace|grant|revoke|"
    r"copy|execute|call|do|vacuum|analyze|reindex|cluster|lock|listen|notify|"
    r"prepare|deallocate|discard|reset|set|show|pg_sleep|pg_terminate_backend|"
    r"pg_cancel_backend|lo_import|lo_export"
    r")\b",
    re.IGNORECASE,
)


def to_float(value: Decimal | float | int | None, digits: int = 2) -> float:
    if value is None:
        return 0.0
    return round(float(value), digits)


def serialize_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return round(float(value), 2)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def clamp_limit(limit: int, default: int = 10, minimum: int = 1, maximum: int = 100) -> int:
    if limit is None:
        return default
    return max(minimum, min(int(limit), maximum))


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def days_ago(days: int) -> datetime:
    return utc_now() - timedelta(days=max(1, days))


def ok_response(**data: Any) -> dict[str, Any]:
    return {"ok": True, **data}


def error_response(message: str) -> dict[str, Any]:
    return {"ok": False, "error": message}


def validate_readonly_sql(sql: str) -> str:
    """Validate that a SQL string is strictly a single read-only SELECT/WITH statement."""
    cleaned = sql.strip()
    if not cleaned:
        raise ValueError("SQL query cannot be empty.")

    # Strip trailing semicolon only; reject any internal semicolons (multi-statement)
    cleaned = cleaned.rstrip(";").strip()
    if ";" in cleaned:
        raise ValueError("Multiple SQL statements are not allowed.")

    # Reject SQL comments that could obfuscate restricted tokens
    if "--" in cleaned or "/*" in cleaned or "*/" in cleaned:
        raise ValueError("SQL comments are not allowed in read-only queries.")

    lowered = cleaned.lower()
    if not (lowered.startswith("select ") or lowered.startswith("with ")):
        raise ValueError("Only SELECT or WITH (CTE) read-only queries are allowed.")

    match = FORBIDDEN_SQL_PATTERN.search(cleaned)
    if match:
        raise ValueError(f"Forbidden SQL keyword detected: '{match.group(1)}'.")

    return cleaned
