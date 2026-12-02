from __future__ import annotations

from typing import Any

from langchain_core.tools import tool
from pydantic import BaseModel, Field
from sqlalchemy import text

from ..database import Base, get_engine
from ._helpers import (
    clamp_limit,
    error_response,
    ok_response,
    serialize_value,
    validate_readonly_sql,
)


@tool
def get_database_schema() -> dict[str, Any]:
    """Return the available PostgreSQL tables and their column names/types for constructing read-only SQL queries."""
    try:
        from .. import db_models  # noqa: F401

        schema = {
            table_name: [
                {
                    "name": col.name,
                    "type": str(col.type),
                    "nullable": col.nullable,
                    "primary_key": col.primary_key,
                }
                for col in table.columns
            ]
            for table_name, table in Base.metadata.tables.items()
        }
        return ok_response(tables=schema)
    except Exception as exc:
        return error_response(f"Failed to inspect schema: {exc}")


class ReadonlySqlInput(BaseModel):
    query: str = Field(
        ...,
        min_length=8,
        max_length=2000,
        description=(
            "A single PostgreSQL SELECT (or WITH ... SELECT) query. "
            "No semicolons, comments, or write/DDL statements allowed."
        ),
    )
    max_rows: int = Field(
        default=50,
        ge=1,
        le=100,
        description="Maximum number of rows to return (default 50, max 100).",
    )


@tool(args_schema=ReadonlySqlInput)
def run_readonly_sql(query: str, max_rows: int = 50) -> dict[str, Any]:
    """Execute a safe read-only PostgreSQL SELECT query inside a READ ONLY transaction with a 5s timeout."""
    try:
        validated_sql = validate_readonly_sql(query)
        safe_max = clamp_limit(max_rows, default=50, maximum=100)

        engine = get_engine()
        with engine.connect() as conn:
            with conn.begin():
                conn.execute(text("SET LOCAL TRANSACTION READ ONLY"))
                conn.execute(text("SET LOCAL statement_timeout = '5000ms'"))
                result = conn.execute(text(validated_sql))
                columns = list(result.keys())
                fetched = result.fetchmany(safe_max + 1)

        truncated = len(fetched) > safe_max
        rows_slice = fetched[:safe_max]
        serialized_rows = [
            {col: serialize_value(val) for col, val in zip(columns, row, strict=False)}
            for row in rows_slice
        ]

        return ok_response(
            columns=columns,
            row_count=len(serialized_rows),
            truncated=truncated,
            rows=serialized_rows,
        )
    except Exception as exc:
        return error_response(f"Read-only SQL rejected or failed: {exc}")


SQL_TOOLS = [
    get_database_schema,
    run_readonly_sql,
]
