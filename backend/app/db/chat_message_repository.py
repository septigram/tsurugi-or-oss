"""Chat message repository."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

import tsurugi_dbapi as tsurugi


class ChatMessageRepository:
    def __init__(self, conn: tsurugi.Connection) -> None:
        self._conn = conn

    def insert(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: dict[str, Any] | None = None,
        message_id: str | None = None,
        created_at: datetime | None = None,
    ) -> dict[str, Any]:
        mid = message_id or str(uuid.uuid4())
        now = created_at or datetime.now(timezone.utc)
        metadata_str = json.dumps(metadata, ensure_ascii=False) if metadata is not None else ""
        sql = (
            "INSERT INTO chat_messages "
            "(message_id, session_id, message_role, content, metadata_json, created_at) "
            "VALUES (:message_id, :session_id, :message_role, :content, :metadata_json, :created_at)"
        )
        with self._conn.cursor() as cur:
            cur.execute(
                sql,
                {
                    "message_id": mid,
                    "session_id": session_id,
                    "message_role": role,
                    "content": content,
                    "metadata_json": metadata_str,
                    "created_at": now,
                },
            )
        self._conn.commit()
        return self._row_to_message(
            (mid, session_id, role, content, metadata_str, now),
        )

    def update_metadata(self, message_id: str, metadata: dict[str, Any]) -> None:
        metadata_str = json.dumps(metadata, ensure_ascii=False)
        sql = "UPDATE chat_messages SET metadata_json = :metadata_json WHERE message_id = :message_id"
        with self._conn.cursor() as cur:
            cur.execute(sql, {"message_id": message_id, "metadata_json": metadata_str})
        self._conn.commit()

    def mark_latest_unsolved_preview_solved(
        self,
        session_id: str,
        input_snapshot: dict[str, Any] | None = None,
    ) -> bool:
        rows = self.list_by_session(session_id)
        for row in reversed(rows):
            meta = row.get("metadata_json") or {}
            if meta.get("message_kind") == "preview" and not meta.get("solved"):
                new_meta = {**meta, "solved": True}
                if input_snapshot is not None:
                    new_meta["input_snapshot"] = input_snapshot
                self.update_metadata(row["message_id"], new_meta)
                return True
        return False

    def list_by_session(self, session_id: str) -> list[dict[str, Any]]:
        sql = (
            "SELECT message_id, session_id, message_role, content, metadata_json, created_at "
            "FROM chat_messages WHERE session_id = :session_id "
            "ORDER BY created_at ASC"
        )
        with self._conn.cursor() as cur:
            cur.execute(sql, {"session_id": session_id})
            rows = cur.fetchall()
        return [self._row_to_message(r) for r in rows]

    def _row_to_message(self, row: tuple) -> dict[str, Any]:
        created_at = row[5]
        if hasattr(created_at, "isoformat"):
            created_at_str = created_at.isoformat()
        else:
            created_at_str = str(created_at)
        metadata_raw = row[4]
        metadata: dict[str, Any] | None = None
        if metadata_raw:
            try:
                metadata = json.loads(metadata_raw)
            except json.JSONDecodeError:
                metadata = None
        return {
            "message_id": row[0],
            "role": row[2],
            "content": row[3],
            "created_at": created_at_str,
            "metadata_json": metadata,
        }
