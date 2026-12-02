from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatHistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    thread_id: str | None = None
    history: list[ChatHistoryItem] = Field(default_factory=list, max_length=12)


class ChatResponse(BaseModel):
    content: str
    widgets: list[dict[str, Any]] = Field(default_factory=list)
    dashboard_updated: bool = False
    tools_used: list[str] = Field(default_factory=list)
    mode: Literal["text", "widgets"] = "text"
    source: Literal["fastapi"] = "fastapi"


class WidgetsListResponse(BaseModel):
    widgets: list[dict[str, Any]] = Field(default_factory=list)


class MoveWidgetRequest(BaseModel):
    widget_id: str = Field(..., min_length=1)
    target_position: int | None = Field(default=None, ge=1)
    direction: Literal["top", "bottom", "up", "down"] | None = None


class ReorderWidgetsRequest(BaseModel):
    ordered_ids: list[str] = Field(..., min_length=1)


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "shopkeeper-backend"
    version: str = "0.1.0"
