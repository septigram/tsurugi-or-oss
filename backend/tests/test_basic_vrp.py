"""Tests for BasicVrpAdapter."""

import time

from app.models.solve import SolveParams
from app.solvers.basic_vrp import BasicVrpAdapter

from tests.conftest import SMALL_VRP


def test_small_vrp_visits_all_customers():
    adapter = BasicVrpAdapter()
    result = adapter.solve(SMALL_VRP, SolveParams(max_time_seconds=30))

    assert result.status in ("OPTIMAL", "FEASIBLE")
    assert result.solution_type == "route_2d"
    visited = {r["node_id"] for r in result.rows}
    assert {1, 2, 3}.issubset(visited)


def test_poc_scale_vrp():
    import sys
    from pathlib import Path

    tools = Path(__file__).resolve().parent.parent.parent / "tools"
    sys.path.insert(0, str(tools))
    from generate_sample import generate_vrp

    data = generate_vrp(num_nodes=50, num_vehicles=10)
    adapter = BasicVrpAdapter()
    start = time.perf_counter()
    result = adapter.solve(data, SolveParams(max_time_seconds=30))
    elapsed = time.perf_counter() - start

    assert result.status in ("OPTIMAL", "FEASIBLE")
    assert elapsed < 30
    visited_customers = {r["node_id"] for r in result.rows if r["node_id"] != 0}
    assert len(visited_customers) == 49
