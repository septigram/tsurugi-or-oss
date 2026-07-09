"""Tests for memo repository."""

import pytest

from app.db import MemoRepository, OptimisticLockError, get_connection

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


def test_memo_save_and_get_cross_session(ensure_db):
    with get_connection() as conn:
        repo = MemoRepository(conn)
        repo.upsert_memo("test-keyword", "hello memo body")
        memo = repo.get_memo("test-keyword")
        assert memo is not None
        assert memo["body"] == "hello memo body"
        keywords = repo.list_keywords("test-")
        assert "test-keyword" in keywords
        # cleanup
        with conn.cursor() as cur:
            cur.execute("DELETE FROM memos WHERE keyword = :kw", {"kw": "test-keyword"})
        conn.commit()


def test_memo_body_too_large(ensure_db):
    with get_connection() as conn:
        repo = MemoRepository(conn)
        with pytest.raises(ValueError):
            repo.upsert_memo("big", "x" * 10241)
