"""Memo API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import OptimisticLockError, get_connection
from app.db.memo_repository import MemoRepository

router = APIRouter(prefix="/memos", tags=["memos"])


class MemoUpdateRequest(BaseModel):
    body: str
    row_version: int | None = None


@router.get("")
def list_memos(prefix: str | None = None):
    with get_connection() as conn:
        repo = MemoRepository(conn)
        return {"keywords": repo.list_keywords(prefix)}


@router.get("/{keyword}")
def get_memo(keyword: str):
    with get_connection() as conn:
        repo = MemoRepository(conn)
        memo = repo.get_memo(keyword)
        if memo is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Memo not found"})
        return memo


@router.put("/{keyword}")
def upsert_memo(keyword: str, body: MemoUpdateRequest):
    with get_connection() as conn:
        repo = MemoRepository(conn)
        try:
            return repo.upsert_memo(keyword, body.body, body.row_version)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail={"error": "validation_error", "message": str(exc)})
        except OptimisticLockError:
            raise HTTPException(status_code=409, detail={"error": "conflict", "message": "row_version mismatch"})
