"""Table naming helpers."""

from __future__ import annotations

import re


def normalize_session_id(session_id: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]", "_", session_id)


def session_table_name(session_id: str, logical_table: str) -> str:
    return f"session_{normalize_session_id(session_id)}_{logical_table}"
