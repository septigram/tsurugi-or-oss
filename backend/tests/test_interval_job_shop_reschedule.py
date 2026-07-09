"""Tests for reschedule mode of IntervalJobShopAdapter."""

from app.models.solve import SolveParams
from app.solvers.interval_job_shop import IntervalJobShopAdapter

from tests.conftest import SMALL_JOB_SHOP


def test_fixed_assignment_respected():
    data = dict(SMALL_JOB_SHOP)
    data["fixed_assignments"] = [
        {"task_id": 0, "sequence": 0, "start_time": 5, "end_time": 8},
    ]
    adapter = IntervalJobShopAdapter()
    result = adapter.solve(data, SolveParams(max_time_seconds=30))

    assert result.status in ("OPTIMAL", "FEASIBLE")
    fixed_row = next(r for r in result.rows if r["task_id"] == 0 and r["sequence"] == 0)
    assert fixed_row["start_time"] == 5
    assert fixed_row["end_time"] == 8


def test_fixed_interval_blocks_resource():
    data = dict(SMALL_JOB_SHOP)
    data["fixed_intervals"] = [{"resource_id": 0, "start_time": 0, "end_time": 10}]
    data["fixed_assignments"] = [
        {"task_id": 1, "sequence": 1, "start_time": 10, "end_time": 12},
    ]
    adapter = IntervalJobShopAdapter()
    result = adapter.solve(data, SolveParams(max_time_seconds=30))

    assert result.status in ("OPTIMAL", "FEASIBLE")
    task1_last = next(r for r in result.rows if r["task_id"] == 1 and r["sequence"] == 1)
    assert task1_last["start_time"] >= 10
