from __future__ import annotations

import os

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .agent import run_chat_agent
from .component_store import (
    clear_widgets,
    delete_widget,
    load_widgets,
    move_widget,
    reorder_widgets,
    toggle_pin_widget,
)
from .crud_routes import router as crud_router
from .schemas import (
    ChatRequest,
    ChatResponse,
    HealthResponse,
    MoveWidgetRequest,
    ReorderWidgetsRequest,
    WidgetsListResponse,
)

load_dotenv()

cors_origins_raw = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000",
)
cors_origins = [origin.strip() for origin in cors_origins_raw.split(",") if origin.strip()]

app = FastAPI(
    title="PulseAI Backend API",
    description="FastAPI backend serving chatbot widget responses and dashboard analytics for PulseAI.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(crud_router)


@app.get("/", tags=["meta"])
def root() -> dict[str, str]:
    return {
        "service": "shopkeeper-backend",
        "docs": "/docs",
        "health": "/health",
        "widgets": "/api/widgets",
        "chat": "/api/chat",
    }


@app.get("/health", response_model=HealthResponse, tags=["meta"])
def health() -> HealthResponse:
    return HealthResponse()


@app.post("/api/chat", response_model=ChatResponse, tags=["chat"])
def chat(payload: ChatRequest) -> ChatResponse:
    try:
        return run_chat_agent(payload.message, history=payload.history)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/widgets", response_model=WidgetsListResponse, tags=["widgets"])
def get_saved_widgets() -> WidgetsListResponse:
    return WidgetsListResponse(widgets=load_widgets())


@app.delete("/api/widgets/{widget_id}", response_model=WidgetsListResponse, tags=["widgets"])
def remove_saved_widget(widget_id: str) -> WidgetsListResponse:
    removed, remaining = delete_widget(widget_id=widget_id)
    if removed is None:
        raise HTTPException(status_code=404, detail=f"Widget '{widget_id}' not found.")
    return WidgetsListResponse(widgets=remaining)


@app.delete("/api/widgets", response_model=WidgetsListResponse, tags=["widgets"])
def clear_saved_widgets() -> WidgetsListResponse:
    clear_widgets()
    return WidgetsListResponse(widgets=[])


@app.patch("/api/widgets/move", response_model=WidgetsListResponse, tags=["widgets"])
def reorder_saved_widget(payload: MoveWidgetRequest) -> WidgetsListResponse:
    moved, _, _, updated = move_widget(
        widget_id=payload.widget_id,
        target_position=payload.target_position,
        direction=payload.direction,
    )
    if moved is None:
        raise HTTPException(status_code=404, detail=f"Widget '{payload.widget_id}' not found.")
    return WidgetsListResponse(widgets=updated)


@app.patch("/api/widgets/{widget_id}/pin", response_model=WidgetsListResponse, tags=["widgets"])
def pin_saved_widget(widget_id: str) -> WidgetsListResponse:
    toggled, updated = toggle_pin_widget(widget_id=widget_id)
    if toggled is None:
        raise HTTPException(status_code=404, detail=f"Widget '{widget_id}' not found.")
    return WidgetsListResponse(widgets=updated)


@app.put("/api/widgets/order", response_model=WidgetsListResponse, tags=["widgets"])
def update_widgets_order(payload: ReorderWidgetsRequest) -> WidgetsListResponse:
    return WidgetsListResponse(widgets=reorder_widgets(payload.ordered_ids))
