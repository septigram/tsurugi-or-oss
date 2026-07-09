"""Memo repository (session-crossing knowledge)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import tsurugi_dbapi as tsurugi

from app.db.input_repository import OptimisticLockError

MAX_BODY_LENGTH = 10240


class MemoRepository:
    def __init__(self, conn: tsurugi.Connection) -> None:
        self._conn = conn

    def list_keywords(self, prefix: str | None = None) -> list[str]:
        if prefix:
            sql = "SELECT keyword FROM memos WHERE keyword LIKE :prefix ORDER BY keyword"
            params = {"prefix": f"{prefix}%"}
        else:
            sql = "SELECT keyword FROM memos ORDER BY keyword"
            params = None
        with self._conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        return [r[0] for r in rows]

    def get_memo(self, keyword: str) -> dict[str, Any] | None:
        sql = "SELECT keyword, body, updated_at, row_version FROM memos WHERE keyword = :keyword"
        with self._conn.cursor() as cur:
            cur.execute(sql, {"keyword": keyword})
            row = cur.fetchone()
        if not row:
            return None
        updated_at = row[2]
        if hasattr(updated_at, "isoformat"):
            updated_at_str = updated_at.isoformat()
        else:
            updated_at_str = str(updated_at)
        return {
            "keyword": row[0],
            "body": row[1],
            "updated_at": updated_at_str,
            "row_version": int(row[3]),
        }

    def upsert_memo(
        self,
        keyword: str,
        body: str,
        expected_version: int | None = None,
    ) -> dict[str, Any]:
        if len(body) > MAX_BODY_LENGTH:
            raise ValueError(f"body exceeds {MAX_BODY_LENGTH} characters")
        now = datetime.now(timezone.utc)
        existing = self.get_memo(keyword)
        with self._conn.cursor() as cur:
            if existing is None:
                cur.execute(
                    "INSERT INTO memos (keyword, body, updated_at, row_version) "
                    "VALUES (:keyword, :body, :updated_at, 1)",
                    {"keyword": keyword, "body": body, "updated_at": now},
                )
                version = 1
            else:
                if expected_version is not None and existing["row_version"] != expected_version:
                    raise OptimisticLockError("row_version mismatch")
                new_version = existing["row_version"] + 1
                cur.execute(
                    "UPDATE memos SET body = :body, updated_at = :updated_at, "
                    "row_version = :row_version WHERE keyword = :keyword "
                    "AND row_version = :expected_version",
                    {
                        "body": body,
                        "updated_at": now,
                        "row_version": new_version,
                        "keyword": keyword,
                        "expected_version": existing["row_version"],
                    },
                )
                if cur.rowcount == 0:
                    raise OptimisticLockError("row_version mismatch")
                version = new_version
        self._conn.commit()
        return {
            "keyword": keyword,
            "body": body,
            "updated_at": now.isoformat(),
            "row_version": version,
        }
