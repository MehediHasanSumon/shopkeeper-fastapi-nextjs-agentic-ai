from __future__ import annotations

from typing import Any, Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from ..component_store import (
    clear_widgets,
    delete_widget,
    load_widgets,
    move_widget,
    rename_widget,
)
from ._helpers import error_response, ok_response


@tool
def list_dashboard_widgets() -> dict[str, Any]:
    """List all widgets currently displayed and saved on the dashboard with their 1-based position, id, type, and title."""
    try:
        widgets = load_widgets()
        summary = [
            {
                "position": idx + 1,
                "id": w.get("id"),
                "type": w.get("type"),
                "title": w.get("title") or w.get("type"),
                "subtitle": w.get("subtitle"),
            }
            for idx, w in enumerate(widgets)
        ]
        return ok_response(count=len(summary), widgets=summary)
    except Exception as exc:
        return error_response(f"Failed to list dashboard widgets: {exc}")


class DeleteDashboardWidgetInput(BaseModel):
    widget_id: str | None = Field(
        default=None,
        description="Exact widget ID (from list_dashboard_widgets).",
    )
    position: int | None = Field(
        default=None,
        ge=1,
        description="1-based position on the dashboard (1 = first/top widget).",
    )
    title_query: str | None = Field(
        default=None,
        description="Case-insensitive substring matching the widget title (e.g. 'Revenue', 'Orders', 'KPI').",
    )
    widget_type: Literal[
        "stat-grid", "chart", "donut", "table", "progress-list", "insight"
    ] | None = Field(
        default=None,
        description="Optional widget type to match if no id/position/title is specified.",
    )


@tool(args_schema=DeleteDashboardWidgetInput)
def delete_dashboard_widget(
    widget_id: str | None = None,
    position: int | None = None,
    title_query: str | None = None,
    widget_type: str | None = None,
) -> dict[str, Any]:
    """Delete a single widget from the dashboard by id, 1-based position, title, or widget type."""
    try:
        if not any([widget_id, position is not None, title_query, widget_type]):
            return error_response(
                "Specify at least one selector: widget_id, position, title_query, or widget_type."
            )

        removed, remaining = delete_widget(
            widget_id=widget_id,
            position=position,
            title_query=title_query,
            widget_type=widget_type,
        )
        if removed is None:
            return error_response("No matching widget found on the dashboard.")

        return ok_response(
            dashboard_mutated=True,
            deleted_widget={
                "id": removed.get("id"),
                "type": removed.get("type"),
                "title": removed.get("title") or removed.get("type"),
            },
            remaining_count=len(remaining),
        )
    except Exception as exc:
        return error_response(f"Failed to delete dashboard widget: {exc}")


class MoveDashboardWidgetInput(BaseModel):
    widget_id: str | None = Field(default=None, description="Exact widget ID.")
    position: int | None = Field(
        default=None,
        ge=1,
        description="Current 1-based position of the widget to move.",
    )
    title_query: str | None = Field(
        default=None,
        description="Case-insensitive substring matching the widget title.",
    )
    widget_type: Literal[
        "stat-grid", "chart", "donut", "table", "progress-list", "insight"
    ] | None = Field(
        default=None,
        description="Optional widget type to identify the widget.",
    )
    target_position: int | None = Field(
        default=None,
        ge=1,
        description="Target 1-based position (1 = top/first). Used if direction is not given.",
    )
    direction: Literal["top", "bottom", "up", "down"] | None = Field(
        default=None,
        description="Relative move direction: 'top', 'bottom', 'up', or 'down'.",
    )


@tool(args_schema=MoveDashboardWidgetInput)
def move_dashboard_widget(
    widget_id: str | None = None,
    position: int | None = None,
    title_query: str | None = None,
    widget_type: str | None = None,
    target_position: int | None = None,
    direction: Literal["top", "bottom", "up", "down"] | None = None,
) -> dict[str, Any]:
    """Move/reorder a widget on the dashboard to a new 1-based position or direction (top/bottom/up/down)."""
    try:
        if not any([widget_id, position is not None, title_query, widget_type]):
            return error_response(
                "Specify which widget to move via widget_id, position, title_query, or widget_type."
            )
        if target_position is None and direction is None:
            return error_response("Specify either target_position or direction ('top', 'bottom', 'up', 'down').")

        moved, old_pos, new_pos, updated = move_widget(
            widget_id=widget_id,
            position=position,
            title_query=title_query,
            widget_type=widget_type,
            target_position=target_position,
            direction=direction,
        )
        if moved is None:
            return error_response("No matching widget found on the dashboard to move.")

        return ok_response(
            dashboard_mutated=True,
            moved_widget={
                "id": moved.get("id"),
                "type": moved.get("type"),
                "title": moved.get("title") or moved.get("type"),
            },
            old_position=old_pos,
            new_position=new_pos,
            total_widgets=len(updated),
        )
    except Exception as exc:
        return error_response(f"Failed to move dashboard widget: {exc}")


class RenameDashboardWidgetInput(BaseModel):
    widget_id: str | None = Field(default=None, description="Exact widget ID.")
    position: int | None = Field(default=None, ge=1, description="1-based position of the widget.")
    title_query: str | None = Field(default=None, description="Current title substring to match.")
    new_title: str | None = Field(default=None, min_length=1, max_length=120, description="New title text.")
    new_subtitle: str | None = Field(default=None, max_length=200, description="Optional new subtitle text.")


@tool(args_schema=RenameDashboardWidgetInput)
def rename_dashboard_widget(
    widget_id: str | None = None,
    position: int | None = None,
    title_query: str | None = None,
    new_title: str | None = None,
    new_subtitle: str | None = None,
) -> dict[str, Any]:
    """Rename a dashboard widget's title or subtitle."""
    try:
        if not new_title and new_subtitle is None:
            return error_response("Provide new_title or new_subtitle.")
        updated_widget, _ = rename_widget(
            widget_id=widget_id,
            position=position,
            title_query=title_query,
            new_title=new_title,
            new_subtitle=new_subtitle,
        )
        if updated_widget is None:
            return error_response("No matching widget found on the dashboard to rename.")

        return ok_response(
            dashboard_mutated=True,
            widget={
                "id": updated_widget.get("id"),
                "type": updated_widget.get("type"),
                "title": updated_widget.get("title"),
                "subtitle": updated_widget.get("subtitle"),
            },
        )
    except Exception as exc:
        return error_response(f"Failed to rename dashboard widget: {exc}")


@tool
def clear_dashboard_widgets() -> dict[str, Any]:
    """Remove all widgets from the dashboard canvas."""
    try:
        removed_count = clear_widgets()
        return ok_response(
            dashboard_mutated=True,
            removed_count=removed_count,
        )
    except Exception as exc:
        return error_response(f"Failed to clear dashboard widgets: {exc}")


DASHBOARD_TOOLS = [
    list_dashboard_widgets,
    delete_dashboard_widget,
    move_dashboard_widget,
    rename_dashboard_widget,
    clear_dashboard_widgets,
]
