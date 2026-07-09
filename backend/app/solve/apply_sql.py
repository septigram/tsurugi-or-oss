"""Build and execute APPLY Solve SQL via tsurugi-dbapi."""

from __future__ import annotations

from typing import Any

import tsurugi_dbapi as tsurugi

_META_COLUMNS = frozenset({"run_id", "status", "objective_value", "row_index"})

_SCHEDULING_COLUMNS = (
    "run_id",
    "status",
    "objective_value",
    "task_id",
    "sequence",
    "resource_id",
    "start_time",
    "end_time",
)

_VRP_COLUMNS = (
    "run_id",
    "status",
    "objective_value",
    "vehicle_id",
    "stop_sequence",
    "node_id",
    "cumulative_distance",
)

_PACKING_COLUMNS = (
    "run_id",
    "status",
    "objective_value",
    "box_id",
    "type_id",
    "x",
    "y",
    "z",
    "box_width",
    "box_height",
    "box_depth",
)


def _sql_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _sql_int32(value: int) -> str:
    """Render int32 for UDTF SQL args (proto int32 = INT4; bare literals are BIGINT)."""
    return f"CAST({int(value)} AS INT)"


def output_columns_for_schema(problem_schema_id: str) -> tuple[str, ...]:
    if problem_schema_id.startswith("routing."):
        return _VRP_COLUMNS
    if problem_schema_id.startswith("packing."):
        return _PACKING_COLUMNS
    return _SCHEDULING_COLUMNS


def build_apply_solve_sql(
    session_id: str,
    problem_schema_id: str,
    solver: str,
    max_time_seconds: int,
) -> str:
    columns = output_columns_for_schema(problem_schema_id)
    select_list = ", ".join(f"r.{col}" for col in columns)
    max_time_sql = _sql_int32(max_time_seconds)
    return f"""SELECT {select_list}
FROM (
  SELECT {_sql_literal(session_id)} AS session_id,
         {_sql_literal(problem_schema_id)} AS problem_schema,
         {_sql_literal(solver)} AS solver,
         {max_time_sql} AS max_time_seconds
) AS p
APPLY Solve(p.session_id, p.problem_schema, p.solver, p.max_time_seconds) AS r"""


def build_apply_verify_sql(max_time_seconds: int) -> str:
    max_time_sql = _sql_int32(max_time_seconds)
    return f"""SELECT v.problem_schema, v.solver, v.status, v.objective_value,
       v.row_count, v.elapsed_seconds, v.ok
FROM (SELECT {max_time_sql} AS max_time_seconds) AS p
APPLY VerifySolvers(p.max_time_seconds) AS v"""


def _row_to_dict(cursor, row: Any) -> dict[str, Any]:
    if hasattr(row, "keys"):
        return dict(row)
    columns = [col[0] for col in cursor.description]
    return dict(zip(columns, row))


def fetch_apply_rows(conn: tsurugi.Connection, sql: str) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(sql)
        return [_row_to_dict(cur, row) for row in cur.fetchall()]


def rows_to_solve_result(
    rows: list[dict[str, Any]],
    solution_type: str,
) -> tuple[str, float | None, list[dict[str, Any]]]:
    if not rows:
        return "UNKNOWN", None, []
    first = rows[0]
    status = str(first.get("status") or "UNKNOWN")
    objective = first.get("objective_value")
    objective_value = float(objective) if objective is not None else None
    result_rows: list[dict[str, Any]] = []
    for row in rows:
        item = {k: v for k, v in row.items() if k not in _META_COLUMNS}
        if item:
            if solution_type == "packing_3d":
                item = _normalize_packing_row(item)
            result_rows.append(item)
    return status, objective_value, result_rows


def _normalize_packing_row(row: dict[str, Any]) -> dict[str, Any]:
    """Map UDTF proto field names to schema output column names."""
    normalized = dict(row)
    if "box_width" in normalized:
        normalized["width"] = normalized.pop("box_width")
    if "box_height" in normalized:
        normalized["height"] = normalized.pop("box_height")
    if "box_depth" in normalized:
        normalized["depth"] = normalized.pop("box_depth")
    return normalized
