from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter, field_validator


class StatCardItemSchema(BaseModel):
    id: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1, max_length=80)
    value: str = Field(..., min_length=1, max_length=40)
    change: str = Field(..., min_length=1, max_length=32)
    trend: Literal["up", "down", "neutral"] = "neutral"
    comparison: str | None = None
    icon: Literal[
        "messages", "clock", "check", "dollar", "users", "cpu", "activity", "trending"
    ] | None = None
    sparkline: list[float] | None = None


class StatGridWidgetSchema(BaseModel):
    id: str = Field(..., min_length=1)
    type: Literal["stat-grid"] = "stat-grid"
    pinned: bool = False
    title: str | None = None
    subtitle: str | None = None
    columns: Literal[2, 3, 4] = 4
    items: list[StatCardItemSchema] = Field(..., min_length=1, max_length=8)


class ChartDataPointSchema(BaseModel):
    label: str = Field(..., min_length=1, max_length=40)
    primary: float
    secondary: float | None = None


class ChartWidgetSchema(BaseModel):
    id: str = Field(..., min_length=1)
    type: Literal["chart"] = "chart"
    pinned: bool = False
    title: str = Field(..., min_length=1, max_length=120)
    subtitle: str | None = None
    variant: Literal["area", "bar"] = "bar"
    allowVariantSwitch: bool = True
    primaryLabel: str = Field(..., min_length=1, max_length=60)
    secondaryLabel: str | None = None
    valuePrefix: str | None = None
    valueSuffix: str | None = None
    data: list[ChartDataPointSchema] = Field(..., min_length=1, max_length=60)


class DonutSliceSchema(BaseModel):
    id: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1, max_length=60)
    value: float = Field(..., ge=0)
    color: str = Field(..., pattern=r"^#[0-9a-fA-F]{6}$")


class DonutWidgetSchema(BaseModel):
    id: str = Field(..., min_length=1)
    type: Literal["donut"] = "donut"
    pinned: bool = False
    title: str = Field(..., min_length=1, max_length=120)
    subtitle: str | None = None
    centerLabel: str = Field(..., min_length=1, max_length=40)
    centerValue: str = Field(..., min_length=1, max_length=32)
    unit: str | None = None
    slices: list[DonutSliceSchema] = Field(..., min_length=1, max_length=12)


class TableColumnSchema(BaseModel):
    key: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1, max_length=50)
    format: Literal["text", "mono", "currency", "number", "badge", "progress"] = "text"
    align: Literal["left", "right", "center"] = "left"
    sortable: bool = True


class DataTableWidgetSchema(BaseModel):
    id: str = Field(..., min_length=1)
    type: Literal["table"] = "table"
    pinned: bool = False
    title: str = Field(..., min_length=1, max_length=120)
    subtitle: str | None = None
    searchable: bool = True
    columns: list[TableColumnSchema] = Field(..., min_length=1, max_length=12)
    rows: list[dict[str, str | int | float]] = Field(..., min_length=1, max_length=100)
    statusFilterKey: str | None = None

    @field_validator("rows")
    @classmethod
    def ensure_row_ids(cls, rows: list[dict[str, str | int | float]]) -> list[dict[str, str | int | float]]:
        for idx, row in enumerate(rows):
            if "id" not in row or not str(row["id"]).strip():
                row["id"] = f"row-{idx + 1}"
        return rows


class ProgressListItemSchema(BaseModel):
    id: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1, max_length=80)
    sublabel: str | None = None
    value: float = Field(..., ge=0)
    maxValue: float = Field(..., gt=0)
    displayValue: str = Field(..., min_length=1, max_length=40)
    color: str | None = None


class ProgressListWidgetSchema(BaseModel):
    id: str = Field(..., min_length=1)
    type: Literal["progress-list"] = "progress-list"
    pinned: bool = False
    title: str = Field(..., min_length=1, max_length=120)
    subtitle: str | None = None
    items: list[ProgressListItemSchema] = Field(..., min_length=1, max_length=15)


class InsightWidgetSchema(BaseModel):
    id: str = Field(..., min_length=1)
    type: Literal["insight"] = "insight"
    pinned: bool = False
    title: str = Field(..., min_length=1, max_length=120)
    summary: str = Field(..., min_length=5, max_length=600)
    tone: Literal["info", "success", "warning"] = "info"
    badge: str | None = None
    highlights: list[str] = Field(default_factory=list, max_length=6)


WidgetSpecSchema = Annotated[
    Union[
        StatGridWidgetSchema,
        ChartWidgetSchema,
        DonutWidgetSchema,
        DataTableWidgetSchema,
        ProgressListWidgetSchema,
        InsightWidgetSchema,
    ],
    Field(discriminator="type"),
]

_WIDGET_ADAPTER = TypeAdapter(WidgetSpecSchema)


def validate_widget_spec(raw: dict) -> dict | None:
    """Strictly validate a widget payload against frontend WidgetSpec schema.

    Returns a clean JSON-safe dict if valid, or None if invalid.
    """
    try:
        validated = _WIDGET_ADAPTER.validate_python(raw)
        return validated.model_dump(exclude_none=True)
    except Exception:
        return None
