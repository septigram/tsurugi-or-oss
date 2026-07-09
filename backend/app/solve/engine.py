"""OR-Tools solver execution (UDTF gRPC server only)."""

from __future__ import annotations

from typing import Any

import tsurugi_dbapi as tsurugi

from app.models.solve import SolveParams, SolveResult
from app.schema_registry import get_registry
from app.solve.errors import SolveInputError
from app.db.input_repository import SessionInputRepository


def execute_solver(
    conn: tsurugi.Connection,
    session_id: str,
    problem_schema_id: str,
    solver: str | None = None,
    params: SolveParams | None = None,
) -> tuple[SolveResult, dict[str, list[dict[str, Any]]], str]:
    """Run adapter.solve after loading session input. Used by UDTF gRPC only."""
    from app.config import settings

    registry = get_registry()
    schema = registry.require(problem_schema_id)
    resolved_solver = schema.resolve_solver(solver)
    solve_params = params or SolveParams(max_time_seconds=settings.default_max_time_seconds)

    input_repo = SessionInputRepository(conn)
    input_data = input_repo.read_all_input(session_id, schema)
    missing = [
        table.logical_name
        for table in schema.input_tables
        if table.required and not input_data.get(table.logical_name)
    ]
    if missing:
        raise SolveInputError(
            f"入力データがありません（{', '.join(missing)}）。"
            "tools/db_init.py または docker compose run --rm db-init でデモデータを投入してください。"
        )

    adapter = schema.load_adapter()
    result = adapter.solve(input_data, solve_params)
    return result, input_data, resolved_solver
