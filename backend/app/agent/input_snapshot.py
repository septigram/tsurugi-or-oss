"""Capture session input rows for chat preview history."""

from __future__ import annotations

from typing import Any

from app.db import SessionInputRepository, get_connection
from app.schema_registry import get_registry


def capture_input_snapshot(session_id: str, problem_schema_id: str) -> dict[str, list[dict[str, Any]]]:
    """Return all input table rows at the current moment (includes row_id / row_version)."""
    schema = get_registry().require(problem_schema_id)
    snapshot: dict[str, list[dict[str, Any]]] = {}
    with get_connection() as conn:
        input_repo = SessionInputRepository(conn)
        for table in schema.input_tables:
            snapshot[table.logical_name] = input_repo.list_rows(
                session_id,
                table.logical_name,
                schema,
            )
    return snapshot
