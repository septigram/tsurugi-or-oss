"""Session and input API routes."""

from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.db import OptimisticLockError, SessionInputRepository, SessionRepository, get_connection
from app.models.api import CreateSessionRequest
from app.schema_registry import get_registry

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("")
def list_sessions(limit: int = 100):
    with get_connection() as conn:
        repo = SessionRepository(conn)
        return repo.list_sessions(limit=limit)


@router.post("")
def create_session(body: CreateSessionRequest):
    registry = get_registry()
    schema = None
    if body.problem_schema_id:
        schema = registry.get(body.problem_schema_id)
        if schema is None:
            raise HTTPException(
                status_code=400,
                detail={"error": "validation_error", "message": "Unknown problem_schema_id"},
            )
    with get_connection() as conn:
        repo = SessionRepository(conn)
        return repo.create_session(body.title, body.problem_schema_id, schema)


@router.get("/{session_id}")
def get_session(session_id: str):
    with get_connection() as conn:
        repo = SessionRepository(conn)
        session = repo.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Session not found"})
        return session


@router.delete("/{session_id}", status_code=204)
def delete_session(session_id: str):
    registry = get_registry()
    with get_connection() as conn:
        repo = SessionRepository(conn)
        session = repo.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Session not found"})
        schema = None
        if session.get("problem_schema_id"):
            schema = registry.get(session["problem_schema_id"])
        repo.delete_session(session_id, schema)
    return None


@router.get("/{session_id}/input/{logical_table}")
def list_input(session_id: str, logical_table: str):
    registry = get_registry()
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        session = session_repo.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Session not found"})
        schema_id = session.get("problem_schema_id")
        if not schema_id:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "No schema on session"})
        schema = registry.require(schema_id)
        input_repo = SessionInputRepository(conn)
        return input_repo.list_rows(session_id, logical_table, schema)


@router.post("/{session_id}/input/{logical_table}")
def create_input_row(session_id: str, logical_table: str, body: dict):
    registry = get_registry()
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        session = session_repo.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Session not found"})
        schema = registry.require(session["problem_schema_id"])
        input_repo = SessionInputRepository(conn)
        return input_repo.insert_row(session_id, logical_table, schema, body)


@router.put("/{session_id}/input/{logical_table}/{row_id}")
def update_input_row(session_id: str, logical_table: str, row_id: int, body: dict):
    registry = get_registry()
    expected_version = body.pop("row_version", None)
    if expected_version is None:
        raise HTTPException(
            status_code=400,
            detail={"error": "validation_error", "message": "row_version is required"},
        )
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        session = session_repo.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Session not found"})
        schema = registry.require(session["problem_schema_id"])
        input_repo = SessionInputRepository(conn)
        try:
            return input_repo.update_row(
                session_id, logical_table, schema, row_id, body, int(expected_version)
            )
        except OptimisticLockError:
            raise HTTPException(
                status_code=409,
                detail={"error": "conflict", "message": "row_version mismatch"},
            )


@router.delete("/{session_id}/input/{logical_table}/{row_id}", status_code=204)
def delete_input_row(session_id: str, logical_table: str, row_id: int):
    registry = get_registry()
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        session = session_repo.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Session not found"})
        schema = registry.require(session["problem_schema_id"])
        input_repo = SessionInputRepository(conn)
        if not input_repo.delete_row(session_id, logical_table, schema, row_id):
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Row not found"})


@router.post("/{session_id}/input/{logical_table}/csv")
async def upload_csv(session_id: str, logical_table: str, file: UploadFile = File(...)):
    registry = get_registry()
    content = (await file.read()).decode("utf-8")
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        session = session_repo.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Session not found"})
        schema = registry.require(session["problem_schema_id"])
        input_repo = SessionInputRepository(conn)
        return input_repo.insert_csv(session_id, logical_table, schema, content)
