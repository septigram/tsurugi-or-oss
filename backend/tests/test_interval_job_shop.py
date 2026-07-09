"""Tests for IntervalJobShopAdapter."""

import time

from app.models.solve import SolveParams
from app.solvers.interval_job_shop import IntervalJobShopAdapter

from tests.conftest import SMALL_JOB_SHOP


def test_small_job_shop_optimal():
    adapter = IntervalJobShopAdapter()
    start = time.perf_counter()
    result = adapter.solve(SMALL_JOB_SHOP, SolveParams(max_time_seconds=30))
    elapsed = time.perf_counter() - start

    assert result.status in ("OPTIMAL", "FEASIBLE")
    assert result.solution_type == "timeline"
    assert len(result.rows) == 4
    assert result.objective_value is not None
    assert elapsed < 30

    for row in result.rows:
        assert row["end_time"] - row["start_time"] > 0


def test_poc_scale_job_shop():
    import sys
    from pathlib import Path

    tools = Path(__file__).resolve().parent.parent.parent / "tools"
    sys.path.insert(0, str(tools))
    from generate_sample import generate_job_shop

    data = generate_job_shop(num_tasks=20, num_resources=10)
    adapter = IntervalJobShopAdapter()
    start = time.perf_counter()
    result = adapter.solve(data, SolveParams(max_time_seconds=30))
    elapsed = time.perf_counter() - start

    assert result.status in ("OPTIMAL", "FEASIBLE")
    assert elapsed < 30
