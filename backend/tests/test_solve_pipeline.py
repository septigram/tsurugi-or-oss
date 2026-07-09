"""Tests for solve pipeline with mocked DB layer."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from app.models.solve import SolveParams
from app.solve.pipeline import SolvePipeline


def test_pipeline_apply_solve_and_saves():
    conn = MagicMock()
    mock_input_data = {
        "tasks": [{"task_id": 0}],
        "operations": [
            {"task_id": 0, "sequence": 0, "resource_id": 0, "duration": 3},
        ],
    }
    mock_udtf_rows = [
        {
            "run_id": "run-1",
            "status": "OPTIMAL",
            "objective_value": 3.0,
            "task_id": 0,
            "sequence": 0,
            "resource_id": 0,
            "start_time": 0,
            "end_time": 3,
        },
    ]

    with (
        patch("app.solve.pipeline.SessionInputRepository") as InputRepo,
        patch("app.solve.pipeline.SolutionRepository") as SolutionRepo,
        patch("app.solve.pipeline.get_registry") as get_reg,
        patch("app.solve.pipeline.fetch_apply_rows", return_value=mock_udtf_rows),
        patch("app.solve.pipeline.build_apply_solve_sql", return_value="SELECT ...") as build_sql,
    ):
        InputRepo.return_value.read_all_input.return_value = mock_input_data
        schema = get_reg.return_value.require.return_value
        schema.resolve_solver.return_value = "cp_sat"
        schema.solution_type = "timeline"

        pipeline = SolvePipeline(conn)
        response = pipeline.solve("sess-1", "scheduling.interval_job_shop", None, SolveParams(max_time_seconds=45))

        build_sql.assert_called_once_with("sess-1", "scheduling.interval_job_shop", "cp_sat", 45)

        assert response.status == "OPTIMAL"
        assert response.solver == "cp_sat"
        assert response.widget_payload["solution_type"] == "timeline"
        SolutionRepo.return_value.save_solve_response.assert_called_once()
