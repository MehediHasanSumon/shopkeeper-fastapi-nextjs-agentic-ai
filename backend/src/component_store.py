from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from .widget_schemas import validate_widget_spec

BACKEND_ROOT = Path(__file__).resolve().parent.parent
COMPONENT_JSON_PATH = BACKEND_ROOT / "component.json"

_STORE_LOCK = threading.Lock()


def _read_raw_unlocked() -> list[dict[str, Any]]:
    if not COMPONENT_JSON_PATH.exists():
        _write_raw_unlocked([])
        return []
    try:
        data = json.loads(COMPONENT_JSON_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("widgets"), list):
            return [w for w in data["widgets"] if isinstance(w, dict)]
        if isinstance(data, list):
            return [w for w in data if isinstance(w, dict)]
    except Exception:
        pass
    return []


def _write_raw_unlocked(widgets: list[dict[str, Any]]) -> None:
    payload = {"widgets": widgets}
    tmp_path = COMPONENT_JSON_PATH.with_suffix(".json.tmp")
    tmp_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    tmp_path.replace(COMPONENT_JSON_PATH)


def load_widgets() -> list[dict[str, Any]]:
    """Load all validated widgets persisted in backend/component.json."""
    with _STORE_LOCK:
        raw = _read_raw_unlocked()
        valid: list[dict[str, Any]] = []
        for item in raw:
            checked = validate_widget_spec(item)
            if checked is not None:
                valid.append(checked)
        return valid


def save_widgets(widgets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate and replace the entire widget list in backend/component.json."""
    valid: list[dict[str, Any]] = []
    for item in widgets:
        checked = validate_widget_spec(item)
        if checked is not None:
            valid.append(checked)
    with _STORE_LOCK:
        _write_raw_unlocked(valid)
    return valid


def append_widgets(new_widgets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate and append new widgets to backend/component.json, returning full updated list."""
    validated_new: list[dict[str, Any]] = []
    for item in new_widgets:
        checked = validate_widget_spec(item)
        if checked is not None:
            validated_new.append(checked)

    with _STORE_LOCK:
        existing = _read_raw_unlocked()
        existing_ids = {str(w.get("id")) for w in existing}
        for w in validated_new:
            if str(w.get("id")) in existing_ids:
                existing = [w if str(old.get("id")) == str(w.get("id")) else old for old in existing]
            else:
                existing.append(w)
                existing_ids.add(str(w.get("id")))
        _write_raw_unlocked(existing)
        return existing


def find_widget_index(
    widgets: list[dict[str, Any]],
    widget_id: str | None = None,
    position: int | None = None,
    title_query: str | None = None,
    widget_type: str | None = None,
) -> int | None:
    """Locate a widget index by ID, 1-based position, title substring, or widget type."""
    if widget_id:
        target = widget_id.strip()
        for idx, w in enumerate(widgets):
            if str(w.get("id", "")) == target:
                return idx

    if position is not None:
        idx = position - 1
        if 0 <= idx < len(widgets):
            return idx

    if title_query:
        q = title_query.strip().lower()
        for idx, w in enumerate(widgets):
            title = str(w.get("title", "")).lower()
            if q and q in title:
                return idx

    if widget_type:
        wt = widget_type.strip().lower()
        for idx, w in enumerate(widgets):
            if str(w.get("type", "")).lower() == wt:
                return idx

    return None


def delete_widget(
    widget_id: str | None = None,
    position: int | None = None,
    title_query: str | None = None,
    widget_type: str | None = None,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Delete a matching widget from component.json. Returns (removed_widget, remaining_widgets)."""
    with _STORE_LOCK:
        widgets = _read_raw_unlocked()
        idx = find_widget_index(
            widgets,
            widget_id=widget_id,
            position=position,
            title_query=title_query,
            widget_type=widget_type,
        )
        if idx is None:
            return None, widgets
        removed = widgets.pop(idx)
        _write_raw_unlocked(widgets)
        return removed, widgets


def move_widget(
    widget_id: str | None = None,
    position: int | None = None,
    title_query: str | None = None,
    widget_type: str | None = None,
    target_position: int | None = None,
    direction: str | None = None,
) -> tuple[dict[str, Any] | None, int | None, int | None, list[dict[str, Any]]]:
    """Move a widget to a new 1-based position or direction ('top', 'bottom', 'up', 'down').

    Returns (moved_widget, old_1based_pos, new_1based_pos, updated_widgets).
    """
    with _STORE_LOCK:
        widgets = _read_raw_unlocked()
        if not widgets:
            return None, None, None, widgets

        old_idx = find_widget_index(
            widgets,
            widget_id=widget_id,
            position=position,
            title_query=title_query,
            widget_type=widget_type,
        )
        if old_idx is None:
            return None, None, None, widgets

        if direction:
            d = direction.strip().lower()
            if d == "top":
                new_idx = 0
            elif d == "bottom":
                new_idx = len(widgets) - 1
            elif d == "up":
                new_idx = max(0, old_idx - 1)
            elif d == "down":
                new_idx = min(len(widgets) - 1, old_idx + 1)
            else:
                new_idx = old_idx
        elif target_position is not None:
            new_idx = max(0, min(len(widgets) - 1, target_position - 1))
        else:
            new_idx = old_idx

        widget = widgets.pop(old_idx)
        widgets.insert(new_idx, widget)
        _write_raw_unlocked(widgets)
        return widget, old_idx + 1, new_idx + 1, widgets


def rename_widget(
    widget_id: str | None = None,
    position: int | None = None,
    title_query: str | None = None,
    new_title: str | None = None,
    new_subtitle: str | None = None,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Update title and/or subtitle of a widget in component.json."""
    with _STORE_LOCK:
        widgets = _read_raw_unlocked()
        idx = find_widget_index(
            widgets,
            widget_id=widget_id,
            position=position,
            title_query=title_query,
        )
        if idx is None:
            return None, widgets

        updated = dict(widgets[idx])
        if new_title is not None and new_title.strip():
            updated["title"] = new_title.strip()[:120]
        if new_subtitle is not None:
            updated["subtitle"] = new_subtitle.strip()[:200]

        checked = validate_widget_spec(updated)
        if checked is None:
            return None, widgets

        widgets[idx] = checked
        _write_raw_unlocked(widgets)
        return checked, widgets


def toggle_pin_widget(
    widget_id: str,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Toggle pinned flag on a widget and keep pinned widgets grouped at the top."""
    with _STORE_LOCK:
        widgets = _read_raw_unlocked()
        idx = find_widget_index(widgets, widget_id=widget_id)
        if idx is None:
            return None, widgets

        updated = dict(widgets[idx])
        new_pinned = not bool(updated.get("pinned", False))
        updated["pinned"] = new_pinned

        checked = validate_widget_spec(updated)
        if checked is None:
            return None, widgets

        widgets.pop(idx)
        if new_pinned:
            # Place right after any existing pinned widgets
            insert_at = 0
            while insert_at < len(widgets) and bool(widgets[insert_at].get("pinned", False)):
                insert_at += 1
            widgets.insert(insert_at, checked)
        else:
            # Place right after remaining pinned widgets
            insert_at = 0
            while insert_at < len(widgets) and bool(widgets[insert_at].get("pinned", False)):
                insert_at += 1
            widgets.insert(insert_at, checked)

        _write_raw_unlocked(widgets)
        return checked, widgets


def reorder_widgets(ordered_ids: list[str]) -> list[dict[str, Any]]:
    """Reorder persisted widgets according to ordered_ids (preserving any unlisted widgets at the end)."""
    with _STORE_LOCK:
        widgets = _read_raw_unlocked()
        by_id = {str(w.get("id")): w for w in widgets}
        reordered: list[dict[str, Any]] = []
        seen: set[str] = set()

        for wid in ordered_ids:
            if wid in by_id and wid not in seen:
                reordered.append(by_id[wid])
                seen.add(wid)

        for w in widgets:
            wid = str(w.get("id"))
            if wid not in seen:
                reordered.append(w)
                seen.add(wid)

        _write_raw_unlocked(reordered)
        return reordered


def clear_widgets() -> int:
    """Clear all widgets from component.json. Returns count removed."""
    with _STORE_LOCK:
        existing = _read_raw_unlocked()
        count = len(existing)
        _write_raw_unlocked([])
        return count
