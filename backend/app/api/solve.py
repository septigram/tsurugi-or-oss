"""Solve API routes."""

from __future__ import annotations

import time

from fastapi import APIRouter, HTTPException

from app.agent.chat_persistence import save_solve_result_message
from app.db import SessionRepository, SolutionRepository, get_connection
from app.models.api import SolveRequestModel
from app.models.solve import SolveParams
from app.schema_registry import get_registry
from app.solve.errors import SolveInputError
from app.solve.pipeline import SolvePipeline

router = APIRouter(prefix="/sessions", tags=["solve"])


@router.post("/{session_id}/solve")
def solve_session(session_id: str, body: SolveRequestModel):
    registry = get_registry()
    schema = registry.get(body.problem_schema)
    if schema is None:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Schema not found"})
    try:
        schema.resolve_solver(body.solver)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"error": "invalid_solver", "message": str(exc)},
        )

    params = SolveParams(
        max_time_seconds=body.params.max_time_seconds if body.params else 30
    )

    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        if session_repo.get_session(session_id) is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Session not found"})
        pipeline = SolvePipeline(conn)
        started = time.perf_counter()
        try:
            response = pipeline.solve(session_id, body.problem_schema, body.solver, params)
        except SolveInputError as exc:
            raise HTTPException(
                status_code=400,
                detail={"error": "missing_input", "message": exc.message},
            ) from exc
        duration_ms = int((time.perf_counter() - started) * 1000)
        infeasible_hint = (
            "\n\n入力データが空、または車両容量不足の可能性があります。"
            "デモデータの再投入（`docker compose run --rm db-init`）を試してください。"
            if response.status == "INFEASIBLE"
            else ""
        )
        save_solve_result_message(
            session_id,
            body.problem_schema,
            f"求解完了: status={response.status}, objective={response.objective_value}{infeasible_hint}",
            response.widget_payload,
            duration_ms,
        )
        return {
            "run_id": response.run_id,
            "status": response.status,
            "objective_value": response.objective_value,
            "solution_type": response.solution_type,
            "problem_schema": response.problem_schema,
            "solver": response.solver,
            "rows": response.rows,
            "widget_payload": response.widget_payload,
        }


@router.get("/{session_id}/solutions")
def list_solutions(session_id: str):
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        if session_repo.get_session(session_id) is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Session not found"})
        repo = SolutionRepository(conn)
        return repo.list_runs(session_id)


@router.get("/{session_id}/solutions/latest")
def get_latest_solution(session_id: str):
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        if session_repo.get_session(session_id) is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Session not found"})
        repo = SolutionRepository(conn)
        response = repo.get_latest(session_id)
        if response is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "No solutions"})
        return _response_dict(response)


@router.get("/{session_id}/solutions/{run_id}")
def get_solution(session_id: str, run_id: str):
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        if session_repo.get_session(session_id) is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Session not found"})
        repo = SolutionRepository(conn)
        response = repo.get_run(session_id, run_id)
        if response is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Run not found"})
        return _response_dict(response)


def _response_dict(response) -> dict:
    return {
        "run_id": response.run_id,
        "status": response.status,
        "objective_value": response.objective_value,
        "solution_type": response.solution_type,
        "problem_schema": response.problem_schema,
        "solver": response.solver,
        "rows": response.rows,
        "widget_payload": response.widget_payload,
    }
