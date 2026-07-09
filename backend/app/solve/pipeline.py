"""Shared solve pipeline for REST API (APPLY) and agent tools."""

from __future__ import annotations

from typing import Any

import tsurugi_dbapi as tsurugi

from app.config import settings
from app.db.input_repository import SessionInputRepository
from app.db.solution_repository import SolutionRepository, new_run_id
from app.log_buffer import log_event
from app.models.solve import SolveParams, SolveResponse
from app.schema_registry import get_registry
from app.solve.apply_sql import (
    build_apply_solve_sql,
    fetch_apply_rows,
    rows_to_solve_result,
)
from app.solve.errors import SolveInputError
from app.solve.input_validation import validate_session_input
from app.solve.widget_builder import build_widget_payload


class SolvePipeline:
    def __init__(self, conn: tsurugi.Connection) -> None:
        self._conn = conn
        self._input_repo = SessionInputRepository(conn)
        self._solution_repo = SolutionRepository(conn)
        self._registry = get_registry()

    def solve(
        self,
        session_id: str,
        problem_schema_id: str,
        solver: str | None = None,
        params: SolveParams | None = None,
    ) -> SolveResponse:
        schema = self._registry.require(problem_schema_id)
        resolved_solver = schema.resolve_solver(solver)
        solve_params = params or SolveParams(max_time_seconds=settings.default_max_time_seconds)

        input_data = self._read_and_validate_input(session_id, schema)
        input_summary = {
            table.logical_name: len(input_data.get(table.logical_name, []))
            for table in schema.input_tables
        }
        log_event(
            "solve_request",
            session_id=session_id,
            problem_schema=problem_schema_id,
            solver=resolved_solver,
            input_rows=input_summary,
        )

        sql = build_apply_solve_sql(
            session_id, problem_schema_id, resolved_solver, solve_params.max_time_seconds
        )
        log_event("tsurugi_sql", session_id=session_id, sql=sql)

        raw_rows = fetch_apply_rows(self._conn, sql)
        status, objective_value, result_rows = rows_to_solve_result(
            raw_rows, schema.solution_type
        )

        if status == "INFEASIBLE":
            log_event(
                "solve_infeasible",
                session_id=session_id,
                problem_schema=problem_schema_id,
                input_rows=input_summary,
                hint=self._infeasible_hint(problem_schema_id, input_data),
            )

        run_id = str(raw_rows[0].get("run_id")) if raw_rows and raw_rows[0].get("run_id") else new_run_id()
        meta = {
            "run_id": run_id,
            "status": status,
            "objective_value": objective_value,
            "problem_schema": problem_schema_id,
            "solver": resolved_solver,
        }
        widget_payload = build_widget_payload(
            schema.solution_type, result_rows, input_data, meta
        )

        response = SolveResponse(
            run_id=run_id,
            status=status,
            objective_value=objective_value,
            solution_type=schema.solution_type,
            problem_schema=problem_schema_id,
            solver=resolved_solver,
            rows=result_rows,
            widget_payload=widget_payload,
        )
        self._solution_repo.save_solve_response(session_id, response)
        log_event(
            "solve_result",
            session_id=session_id,
            problem_schema=problem_schema_id,
            status=response.status,
            objective_value=response.objective_value,
            row_count=len(response.rows),
        )
        return response

    def _read_and_validate_input(
        self, session_id: str, schema: Any
    ) -> dict[str, list[dict[str, Any]]]:
        input_data, errors = validate_session_input(session_id, schema, self._input_repo)
        if errors:
            missing = [e.table for e in errors if e.code == "missing_required_table"]
            raise SolveInputError(
                f"入力データがありません（{', '.join(missing)}）。"
                "tools/db_init.py または docker compose run --rm db-init でデモデータを投入してください。"
            )
        return input_data

    @staticmethod
    def _infeasible_hint(problem_schema_id: str, input_data: dict[str, list[dict[str, Any]]]) -> str:
        if problem_schema_id == "routing.basic_vrp":
            nodes = input_data.get("nodes", [])
            vehicles = input_data.get("vehicles", [])
            demand = sum(int(n.get("demand", 0)) for n in nodes if int(n.get("node_id", -1)) != 0)
            capacity = sum(int(v.get("capacity", 0)) for v in vehicles)
            if capacity < demand:
                return f"total_demand={demand} exceeds total_capacity={capacity}"
        return "solver returned no solution"


def run_solve(
    session_id: str,
    problem_schema_id: str,
    solver: str | None = None,
    params: SolveParams | None = None,
) -> SolveResponse:
    """Entry point for agent tools (opens DB connection, APPLY Solve via Tsurugi)."""
    from app.db.connection import get_connection

    with get_connection() as conn:
        pipeline = SolvePipeline(conn)
        return pipeline.solve(session_id, problem_schema_id, solver, params)
