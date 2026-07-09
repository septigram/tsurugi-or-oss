"""Session repository."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import tsurugi_dbapi as tsurugi

from app.db.input_repository import SessionInputRepository
from app.db.naming import session_table_name
from app.schema_registry.registry import ProblemSchema


class SessionRepository:
    def __init__(self, conn: tsurugi.Connection) -> None:
        self._conn = conn
        self._input_repo = SessionInputRepository(conn)

    def list_sessions(self, limit: int = 100) -> list[dict[str, Any]]:
        sql = (
            "SELECT session_id, title, problem_schema_id, created_at, row_version "
            "FROM sessions ORDER BY created_at DESC"
        )
        with self._conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
        return [self._row_to_session(r) for r in rows[:limit]]

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        sql = (
            "SELECT session_id, title, problem_schema_id, created_at, row_version "
            "FROM sessions WHERE session_id = :session_id"
        )
        with self._conn.cursor() as cur:
            cur.execute(sql, {"session_id": session_id})
            row = cur.fetchone()
        return self._row_to_session(row) if row else None

    def create_session(
        self,
        title: str,
        problem_schema_id: str | None,
        schema: ProblemSchema | None,
    ) -> dict[str, Any]:
        session_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        sql = (
            "INSERT INTO sessions (session_id, title, problem_schema_id, created_at, row_version) "
            "VALUES (:session_id, :title, :problem_schema_id, :created_at, 1)"
        )
        with self._conn.cursor() as cur:
            cur.execute(
                sql,
                {
                    "session_id": session_id,
                    "title": title,
                    "problem_schema_id": problem_schema_id,
                    "created_at": now,
                },
            )
        self._conn.commit()
        if schema is not None:
            self._input_repo.create_tables(session_id, schema)
        return {
            "session_id": session_id,
            "title": title,
            "problem_schema_id": problem_schema_id,
            "created_at": now.isoformat(),
            "row_version": 1,
        }

    def update_problem_schema(
        self,
        session_id: str,
        problem_schema_id: str,
        schema: ProblemSchema,
    ) -> None:
        sql = (
            "UPDATE sessions SET problem_schema_id = :problem_schema_id, "
            "row_version = row_version + 1 WHERE session_id = :session_id"
        )
        with self._conn.cursor() as cur:
            cur.execute(
                sql,
                {"session_id": session_id, "problem_schema_id": problem_schema_id},
            )
        self._conn.commit()
        self._input_repo.create_tables(session_id, schema)

    def delete_session(self, session_id: str, schema: ProblemSchema | None) -> bool:
        session = self.get_session(session_id)
        if session is None:
            return False
        if schema is not None:
            for table in schema.input_tables:
                table_name = session_table_name(session_id, table.logical_name)
                with self._conn.cursor() as cur:
                    cur.execute(f"DROP TABLE IF EXISTS {table_name}")
        self._conn.commit()
        with self._conn.cursor() as cur:
            cur.execute("DELETE FROM sessions WHERE session_id = :session_id", {"session_id": session_id})
        self._conn.commit()
        return True

    @staticmethod
    def _row_to_session(row: tuple) -> dict[str, Any]:
        created_at = row[3]
        if hasattr(created_at, "isoformat"):
            created_at_str = created_at.isoformat()
        else:
            created_at_str = str(created_at)
        return {
            "session_id": row[0],
            "title": row[1],
            "problem_schema_id": row[2],
            "created_at": created_at_str,
            "row_version": int(row[4]),
        }
