"""Small undo helpers for Streamlit session and recent file actions."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any, Iterable, MutableMapping


UNDO_STACK_KEY = "_undo_stack"
FILE_UNDO_STACK_KEY = "_file_undo_stack"

DEFAULT_STATE_KEYS = [
    "scraped_data",
    "scraped_metadata",
    "generated_script",
    "generated_notes",
    "current_topic",
    "current_page",
    "scrape_summary",
    "scrape_errors",
    "selected_album",
    "selected_album_index",
    "selected_sources",
    "script_fact_check",
]


def _get(state: MutableMapping[str, Any], key: str, default: Any = None) -> Any:
    if hasattr(state, "get"):
        return state.get(key, default)
    return state[key] if key in state else default


def _set(state: MutableMapping[str, Any], key: str, value: Any) -> None:
    state[key] = value


def _delete(state: MutableMapping[str, Any], key: str) -> None:
    if key in state:
        del state[key]


def _bounded_push(state: MutableMapping[str, Any], stack_key: str, item: dict, max_depth: int) -> None:
    stack = list(_get(state, stack_key, []))
    stack.append(item)
    if len(stack) > max_depth:
        stack = stack[-max_depth:]
    _set(state, stack_key, stack)


def push_undo_state(
    state: MutableMapping[str, Any],
    action_label: str,
    keys: Iterable[str] | None = None,
    max_depth: int = 8,
) -> None:
    """Snapshot the user-facing workflow state before a destructive UI action."""
    snapshot_keys = list(keys or DEFAULT_STATE_KEYS)
    values = {}
    present_keys = []
    for key in snapshot_keys:
        if key in state:
            present_keys.append(key)
            values[key] = deepcopy(_get(state, key))

    _bounded_push(
        state,
        UNDO_STACK_KEY,
        {
            "action_label": action_label,
            "keys": snapshot_keys,
            "present_keys": present_keys,
            "values": values,
        },
        max_depth,
    )


def undo_last_state(
    state: MutableMapping[str, Any],
    keys: Iterable[str] | None = None,
) -> dict | None:
    """Restore the last workflow snapshot and return its metadata."""
    stack = list(_get(state, UNDO_STACK_KEY, []))
    if not stack:
        return None

    snapshot = stack.pop()
    _set(state, UNDO_STACK_KEY, stack)

    allowed_keys = set(keys or snapshot.get("keys") or DEFAULT_STATE_KEYS)
    present_keys = set(snapshot.get("present_keys", []))
    values = snapshot.get("values", {})

    for key in allowed_keys:
        if key in present_keys:
            _set(state, key, deepcopy(values.get(key)))
        else:
            _delete(state, key)
    return snapshot


def undo_available(state: MutableMapping[str, Any]) -> bool:
    return bool(_get(state, UNDO_STACK_KEY, []))


def last_undo_label(state: MutableMapping[str, Any]) -> str:
    stack = list(_get(state, UNDO_STACK_KEY, []))
    return stack[-1].get("action_label", "") if stack else ""


def record_created_path(
    state: MutableMapping[str, Any],
    path: str | Path,
    action_label: str,
    max_depth: int = 8,
) -> None:
    _bounded_push(
        state,
        FILE_UNDO_STACK_KEY,
        {
            "operation": "delete_path",
            "path": str(Path(path)),
            "action_label": action_label,
        },
        max_depth,
    )


def record_replaced_file(
    state: MutableMapping[str, Any],
    path: str | Path,
    action_label: str,
    max_depth: int = 8,
) -> None:
    target = Path(path)
    existed = target.exists()
    _bounded_push(
        state,
        FILE_UNDO_STACK_KEY,
        {
            "operation": "restore_file",
            "path": str(target),
            "action_label": action_label,
            "existed": existed,
            "previous_text": target.read_text(encoding="utf-8") if existed and target.is_file() else None,
        },
        max_depth,
    )


def pop_file_undo(state: MutableMapping[str, Any]) -> dict | None:
    stack = list(_get(state, FILE_UNDO_STACK_KEY, []))
    if not stack:
        return None
    item = stack.pop()
    _set(state, FILE_UNDO_STACK_KEY, stack)
    return item


def file_undo_available(state: MutableMapping[str, Any]) -> bool:
    return bool(_get(state, FILE_UNDO_STACK_KEY, []))


def last_file_undo_label(state: MutableMapping[str, Any]) -> str:
    stack = list(_get(state, FILE_UNDO_STACK_KEY, []))
    return stack[-1].get("action_label", "") if stack else ""
