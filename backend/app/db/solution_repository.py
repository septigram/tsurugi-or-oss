"""Optimization run and solution persistence."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

import tsurugi_dbapi as tsurugi

from app.models.solve import SolveResponse


class SolutionRepository:
    def __init__(self, conn: tsurugi.Connection) -> None:
        self._conn = conn

    def save_solve_response(self, session_id: str, response: SolveResponse) -> None:
        now = datetime.now(timezone.utc)
        obj_val = response.objective_value if response.objective_value is not None else 0.0
        sql = (
            "INSERT INTO optimization_runs "
            "(run_id, session_id, problem_schema, solver, status, objective_value, "
            "solution_type, solved_at) "
            "VALUES (:run_id, :session_id, :problem_schema, :solver, :status, "
            ":objective_value, :solution_type, :solved_at)"
        )
        with self._conn.cursor() as cur:
            cur.execute(
                sql,
                {
                    "run_id": response.run_id,
                    "session_id": session_id,
                    "problem_schema": response.problem_schema,
                    "solver": response.solver,
                    "status": response.status,
                    "objective_value": obj_val,
                    "solution_type": response.solution_type,
                    "solved_at": now,
                },
            )
            for idx, row in enumerate(response.rows):
                cur.execute(
                    "INSERT INTO solution_rows (run_id, row_index, payload_json) "
                    "VALUES (:run_id, :row_index, :payload_json)",
                    {
                        "run_id": response.run_id,
                        "row_index": idx,
                        "payload_json": json.dumps(row, ensure_ascii=False),
                    },
                )
        self._conn.commit()

    def list_runs(self, session_id: str) -> list[dict[str, Any]]:
        sql = (
            "SELECT run_id, session_id, problem_schema, solver, status, "
            "objective_value, solution_type, solved_at "
            "FROM optimization_runs WHERE session_id = :session_id "
            "ORDER BY solved_at DESC"
        )
        with self._conn.cursor() as cur:
            cur.execute(sql, {"session_id": session_id})
            rows = cur.fetchall()
        return [self._run_row(r) for r in rows]

    def get_run(self, session_id: str, run_id: str) -> SolveResponse | None:
        sql = (
            "SELECT run_id, problem_schema, solver, status, objective_value, solution_type "
            "FROM optimization_runs WHERE session_id = :session_id AND run_id = :run_id"
        )
        with self._conn.cursor() as cur:
            cur.execute(sql, {"session_id": session_id, "run_id": run_id})
            run = cur.fetchone()
            if not run:
                return None
            cur.execute(
                "SELECT payload_json FROM solution_rows WHERE run_id = :run_id ORDER BY row_index",
                {"run_id": run_id},
            )
            solution_rows = cur.fetchall()
        rows = [json.loads(r[0]) for r in solution_rows]
        return SolveResponse(
            run_id=run[0],
            status=run[3],
            objective_value=run[4],
            solution_type=run[5],
            problem_schema=run[1],
            solver=run[2],
            rows=rows,
            widget_payload={},
        )

    def get_latest(self, session_id: str) -> SolveResponse | None:
        runs = self.list_runs(session_id)
        if not runs:
            return None
        return self.get_run(session_id, runs[0]["run_id"])

    @staticmethod
    def _run_row(row: tuple) -> dict[str, Any]:
        solved_at = row[7]
        if hasattr(solved_at, "isoformat"):
            solved_at_str = solved_at.isoformat()
        else:
            solved_at_str = str(solved_at)
        return {
            "run_id": row[0],
            "session_id": row[1],
            "problem_schema": row[2],
            "solver": row[3],
            "status": row[4],
            "objective_value": row[5],
            "solution_type": row[6],
            "solved_at": solved_at_str,
        }


def new_run_id() -> str:
    return str(uuid.uuid4())
