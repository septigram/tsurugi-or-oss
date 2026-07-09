#!/usr/bin/env python3
"""Seed demo sessions and input tables with sample data (idempotent)."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT / "backend"))
sys.path.insert(0, str(_REPO_ROOT / "tools"))

from app.db import SessionInputRepository, get_connection
from app.schema_registry import get_registry
from generate_sample import generate_container_3d, generate_job_shop, generate_reschedule, generate_vrp

DEMO_SESSIONS = [
    ("demo-sched-001", "製造ラインスケジュール計画デモ", "scheduling.interval_job_shop", lambda: generate_job_shop()),
    (
        "demo-sched-002",
        "製造ラインスケジュール計画（固定あり）デモ",
        "scheduling.interval_job_shop_reschedule",
        lambda: generate_reschedule(),
    ),
    ("demo-vrp-001", "車両配送経路 デモ", "routing.basic_vrp", lambda: generate_vrp(num_nodes=15, num_vehicles=5, seed=42)),
    (
        "demo-pack-001",
        "コンテナ箱詰めデモ",
        "packing.container_3d",
        lambda: generate_container_3d(seed=42),
    ),
]


def _ensure_session(conn, session_id: str, title: str, problem_schema_id: str) -> None:
    with conn.cursor() as cur:
        cur.execute("SELECT session_id FROM sessions WHERE session_id = :id", {"id": session_id})
        if cur.fetchone():
            return
        cur.execute(
            "INSERT INTO sessions (session_id, title, problem_schema_id, created_at, row_version) "
            "VALUES (:session_id, :title, :problem_schema_id, :created_at, 1)",
            {
                "session_id": session_id,
                "title": title,
                "problem_schema_id": problem_schema_id,
                "created_at": datetime.now(timezone.utc),
            },
        )
    conn.commit()


def _table_empty(conn, table_name: str) -> bool:
    with conn.cursor() as cur:
        try:
            cur.execute(f"SELECT COUNT(*) FROM {table_name}")
            row = cur.fetchone()
            return int(row[0]) == 0
        except Exception:
            return True


def _clear_session_input(conn, session_id: str, schema) -> None:
    from app.db.naming import session_table_name

    with conn.cursor() as cur:
        for table in schema.input_tables:
            tname = session_table_name(session_id, table.logical_name)
            try:
                cur.execute(f"DELETE FROM {tname}")
            except Exception:
                pass
    conn.commit()


def seed_demo_data(force: bool = False) -> None:
    registry = get_registry()
    with get_connection() as conn:
        input_repo = SessionInputRepository(conn)
        for session_id, title, schema_id, generator in DEMO_SESSIONS:
            schema = registry.require(schema_id)
            _ensure_session(conn, session_id, title, schema_id)
            input_repo.create_tables(session_id, schema)
            first_table = schema.input_tables[0].logical_name
            from app.db.naming import session_table_name

            if not force and not _table_empty(conn, session_table_name(session_id, first_table)):
                print(f"Skip (exists): {session_id}")
                continue
            if force:
                _clear_session_input(conn, session_id, schema)
            data = generator()
            for table_name, rows in data.items():
                for row in rows:
                    input_repo.insert_row(session_id, table_name, schema, row)
            print(f"Seeded: {session_id} ({schema_id})")


if __name__ == "__main__":
    seed_demo_data()
