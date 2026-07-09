"""Tests for chat message repository."""

import sys
import uuid
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_REPO_ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "tools"))

from app.db import ChatMessageRepository, SessionRepository, get_connection
from app.schema_registry import get_registry
from db_init import apply_ddl

pytestmark = pytest.mark.integration


def _available():
    try:
        with get_connection() as conn:
            conn.list_tables()
        return True
    except Exception:
        return False


@pytest.fixture
def ensure_db():
    if not _available():
        pytest.skip("Tsurugi not available")
    apply_ddl()


def _create_test_session(conn) -> str:
    repo = SessionRepository(conn)
    schema = get_registry().require("scheduling.interval_job_shop")
    session = repo.create_session("chat-msg-test", "scheduling.interval_job_shop", schema)
    return session["session_id"]


def _cleanup_session(conn, session_id: str) -> None:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM chat_messages WHERE session_id = :sid", {"sid": session_id})
        cur.execute("DELETE FROM sessions WHERE session_id = :sid", {"sid": session_id})
    conn.commit()


def test_insert_and_list_by_session(ensure_db):
    with get_connection() as conn:
        session_id = _create_test_session(conn)
        try:
            repo = ChatMessageRepository(conn)
            repo.insert(session_id, "user", "hello")
            repo.insert(
                session_id,
                "assistant",
                "hi there",
                metadata={"meta": "1.0 s model"},
            )
            messages = repo.list_by_session(session_id)
            assert len(messages) == 2
            assert messages[0]["role"] == "user"
            assert messages[0]["content"] == "hello"
            assert messages[1]["role"] == "assistant"
            assert messages[1]["metadata_json"] == {"meta": "1.0 s model"}
            assert messages[0]["message_id"]
            assert messages[0]["created_at"]
        finally:
            _cleanup_session(conn, session_id)


def test_list_by_session_isolation(ensure_db):
    with get_connection() as conn:
        sid_a = _create_test_session(conn)
        sid_b = _create_test_session(conn)
        try:
            repo = ChatMessageRepository(conn)
            repo.insert(sid_a, "user", "only in A")
            repo.insert(sid_b, "user", "only in B")
            assert len(repo.list_by_session(sid_a)) == 1
            assert repo.list_by_session(sid_a)[0]["content"] == "only in A"
            assert len(repo.list_by_session(sid_b)) == 1
        finally:
            _cleanup_session(conn, sid_a)
            _cleanup_session(conn, sid_b)


def test_insert_with_explicit_message_id(ensure_db):
    with get_connection() as conn:
        session_id = _create_test_session(conn)
        mid = str(uuid.uuid4())
        try:
            repo = ChatMessageRepository(conn)
            saved = repo.insert(session_id, "user", "test", message_id=mid)
            assert saved["message_id"] == mid
            listed = repo.list_by_session(session_id)
            assert listed[0]["message_id"] == mid
        finally:
            _cleanup_session(conn, session_id)


def test_preview_metadata_update_and_mark_solved(ensure_db):
    with get_connection() as conn:
        session_id = _create_test_session(conn)
        try:
            repo = ChatMessageRepository(conn)
            preview_meta = {
                "message_kind": "preview",
                "problem_schema_id": "scheduling.interval_job_shop",
                "preview_id": "p-1",
                "solved": False,
            }
            saved = repo.insert(session_id, "assistant", "", metadata=preview_meta)
            repo.update_metadata(saved["message_id"], {**preview_meta, "solved": True})
            listed = repo.list_by_session(session_id)
            assert listed[0]["metadata_json"]["solved"] is True

            repo.insert(
                session_id,
                "assistant",
                "",
                metadata={**preview_meta, "preview_id": "p-2", "solved": False},
            )
            repo.mark_latest_unsolved_preview_solved(session_id, input_snapshot={"tasks": [{"row_id": 1}]})
            listed = repo.list_by_session(session_id)
            assert listed[0]["metadata_json"]["solved"] is True
            assert listed[1]["metadata_json"]["solved"] is True
            assert listed[1]["metadata_json"]["input_snapshot"] == {"tasks": [{"row_id": 1}]}

            assert repo.mark_latest_unsolved_preview_solved(session_id) is False
        finally:
            _cleanup_session(conn, session_id)
