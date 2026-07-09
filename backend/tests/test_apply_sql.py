"""Tests for APPLY Solve SQL builder."""

from __future__ import annotations

from app.solve.apply_sql import build_apply_solve_sql, build_apply_verify_sql, rows_to_solve_result


def test_build_apply_solve_sql_four_args_with_cast():
    sql = build_apply_solve_sql("demo-sched-001", "scheduling.interval_job_shop", "cp_sat", 30)
    assert "APPLY Solve(p.session_id, p.problem_schema, p.solver, p.max_time_seconds)" in sql
    assert "CAST(30 AS INT) AS max_time_seconds" in sql
    assert "'demo-sched-001'" in sql


def test_build_apply_verify_sql_cast():
    sql = build_apply_verify_sql(30)
    assert "CAST(30 AS INT) AS max_time_seconds" in sql
    assert "APPLY VerifySolvers(p.max_time_seconds)" in sql


def test_build_apply_solve_sql_packing():
    sql = build_apply_solve_sql("demo-pack-001", "packing.container_3d", "cp_sat", 30)
    assert "packing.container_3d" in sql
    assert "r.box_id" in sql
    assert "r.box_width" in sql


def test_rows_to_solve_result_packing_normalizes_columns():
    rows = [
        {
            "run_id": "r1",
            "status": "OPTIMAL",
            "objective_value": 100.0,
            "box_id": 0,
            "type_id": 1,
            "x": 0,
            "y": 0,
            "z": 0,
            "box_width": 40,
            "box_height": 30,
            "box_depth": 50,
        },
    ]
    status, objective, result_rows = rows_to_solve_result(rows, "packing_3d")
    assert status == "OPTIMAL"
    assert result_rows[0]["width"] == 40
    assert result_rows[0]["height"] == 30
    assert result_rows[0]["depth"] == 50
    assert "box_width" not in result_rows[0]


def test_rows_to_solve_result_strips_meta():
    rows = [
        {
            "run_id": "r1",
            "status": "OPTIMAL",
            "objective_value": 10.0,
            "task_id": 1,
            "sequence": 0,
            "resource_id": 0,
            "start_time": 0,
            "end_time": 5,
        },
    ]
    status, objective, result_rows = rows_to_solve_result(rows, "timeline")
    assert status == "OPTIMAL"
    assert objective == 10.0
    assert result_rows[0]["task_id"] == 1
    assert "run_id" not in result_rows[0]
