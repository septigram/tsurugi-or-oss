"""Persist chat messages during SSE streaming."""

from __future__ import annotations

import uuid
from typing import Any

from app.agent.input_snapshot import capture_input_snapshot
from app.db import ChatMessageRepository, get_connection


def format_solve_meta(duration_ms: int) -> str:
    return f"{duration_ms / 1000:.1f} s"


def format_assistant_meta(
    duration_ms: int,
    model: str,
    usage: dict[str, Any] | None = None,
) -> str:
    sec = f"{duration_ms / 1000:.1f}"
    usage_str = ""
    if usage:
        peak = usage.get("prompt_tokens_peak")
        limit = usage.get("context_limit")
        if peak is not None and limit is not None:
            usage_str = f" {peak} / {limit}"
    return f"{sec} s {model}{usage_str}"


class ChatStreamCollector:
    """Collect SSE events and build assistant metadata for persistence."""

    def __init__(self) -> None:
        self.assistant_content = ""
        self.widget_payload: dict[str, Any] | None = None
        self.duration_ms = 0
        self.model = ""
        self.usage: dict[str, Any] | None = None

    def on_event(self, event: str, data: dict[str, Any]) -> None:
        if event == "token":
            content = data.get("content", "")
            if isinstance(content, str):
                self.assistant_content += content
        elif event == "replace":
            content = data.get("content", "")
            if isinstance(content, str):
                self.assistant_content = content
        elif event == "widget":
            wp = data.get("widget_payload")
            if isinstance(wp, dict) and wp:
                self.widget_payload = wp
            dm = data.get("duration_ms")
            if isinstance(dm, (int, float)):
                self.duration_ms = int(dm)
        elif event == "usage":
            self.usage = data
        elif event == "done":
            dm = data.get("duration_ms")
            if isinstance(dm, (int, float)):
                self.duration_ms = int(dm)
            model = data.get("model")
            if isinstance(model, str):
                self.model = model

    def build_metadata(self) -> dict[str, Any] | None:
        metadata: dict[str, Any] = {}
        if self.widget_payload:
            metadata["widget_payload"] = self.widget_payload
            if self.duration_ms:
                metadata["meta"] = format_solve_meta(self.duration_ms)
        elif self.model:
            metadata["meta"] = format_assistant_meta(self.duration_ms, self.model, self.usage)
        return metadata or None


def save_user_message_if_new(session_id: str, messages: list[dict[str, str]]) -> None:
    """Persist the latest user message when it is not already the last stored message."""
    last_user = None
    for msg in reversed(messages):
        if msg.get("role") == "user" and msg.get("content"):
            last_user = msg
            break
    if last_user is None:
        return
    with get_connection() as conn:
        repo = ChatMessageRepository(conn)
        existing = repo.list_by_session(session_id)
        if existing:
            last = existing[-1]
            if last["role"] == "user" and last["content"] == last_user["content"]:
                return
        repo.insert(session_id, "user", last_user["content"])


def save_assistant_message(
    session_id: str,
    content: str,
    metadata: dict[str, Any] | None = None,
) -> None:
    if not content.strip() and not metadata:
        return
    with get_connection() as conn:
        ChatMessageRepository(conn).insert(session_id, "assistant", content, metadata=metadata)


def save_preview_message(session_id: str, problem_schema_id: str) -> None:
    """Persist a problem preview marker with input snapshot for session history restoration."""
    preview_id = str(uuid.uuid4())
    metadata: dict[str, Any] = {
        "message_kind": "preview",
        "problem_schema_id": problem_schema_id,
        "preview_id": preview_id,
        "solved": False,
        "input_snapshot": capture_input_snapshot(session_id, problem_schema_id),
    }
    with get_connection() as conn:
        ChatMessageRepository(conn).insert(session_id, "assistant", "", metadata=metadata)


def _insert_solved_preview_message(
    repo: ChatMessageRepository,
    session_id: str,
    problem_schema_id: str,
    input_snapshot: dict[str, Any],
) -> None:
    """Persist a solved preview when solve runs without a prior DB preview row."""
    metadata: dict[str, Any] = {
        "message_kind": "preview",
        "problem_schema_id": problem_schema_id,
        "preview_id": str(uuid.uuid4()),
        "solved": True,
        "input_snapshot": input_snapshot,
    }
    repo.insert(session_id, "assistant", "", metadata=metadata)


def save_solve_result_message(
    session_id: str,
    problem_schema_id: str,
    content: str,
    widget_payload: dict[str, Any] | None,
    duration_ms: int,
) -> None:
    """Persist a solve result as an assistant message with widget metadata."""
    metadata: dict[str, Any] = {"meta": format_solve_meta(duration_ms)}
    if widget_payload:
        metadata["widget_payload"] = widget_payload
    input_snapshot = capture_input_snapshot(session_id, problem_schema_id)
    with get_connection() as conn:
        repo = ChatMessageRepository(conn)
        marked = repo.mark_latest_unsolved_preview_solved(session_id, input_snapshot=input_snapshot)
        if not marked:
            _insert_solved_preview_message(repo, session_id, problem_schema_id, input_snapshot)
        repo.insert(session_id, "assistant", content, metadata=metadata)
