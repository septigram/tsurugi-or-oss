"""Tests for Container3dAdapter."""

from __future__ import annotations

import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_REPO_ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "tools"))

from app.models.solve import SolveParams
from app.solvers.container_3d import Container3dAdapter, _expand_boxes
from generate_sample import generate_container_3d


def _small_input() -> dict:
    return {
        "container": [{"width": 100, "height": 100, "depth": 100}],
        "box_types": [
            {"type_id": 1, "width": 40, "height": 30, "depth": 50, "quantity": 2, "label": "a"},
            {"type_id": 2, "width": 30, "height": 20, "depth": 40, "quantity": 1, "label": "b"},
        ],
    }


def test_expand_boxes():
    boxes = _expand_boxes(_small_input()["box_types"])
    assert len(boxes) == 3
    assert boxes[0]["box_id"] == 0
    assert boxes[2]["box_id"] == 2


def test_solve_small_feasible():
    adapter = Container3dAdapter()
    result = adapter.solve(_small_input(), SolveParams(max_time_seconds=30))
    assert result.status in ("OPTIMAL", "FEASIBLE")
    assert result.solution_type == "packing_3d"
    assert len(result.rows) == 3
    assert result.objective_value is not None


def test_solve_boxes_non_overlapping():
    adapter = Container3dAdapter()
    result = adapter.solve(_small_input(), SolveParams(max_time_seconds=30))
    assert result.status in ("OPTIMAL", "FEASIBLE")
    rows = result.rows
    for i, a in enumerate(rows):
        for b in rows[i + 1 :]:
            assert not _boxes_overlap(a, b)


def test_solve_boxes_within_container():
    adapter = Container3dAdapter()
    c = _small_input()["container"][0]
    result = adapter.solve(_small_input(), SolveParams(max_time_seconds=30))
    for row in result.rows:
        assert row["x"] >= 0
        assert row["y"] >= 0
        assert row["z"] >= 0
        assert row["x"] + row["depth"] <= c["depth"]
        assert row["y"] + row["width"] <= c["width"]
        assert row["z"] + row["height"] <= c["height"]


def test_objective_equals_max_occupied_x():
    adapter = Container3dAdapter()
    result = adapter.solve(_small_input(), SolveParams(max_time_seconds=30))
    max_x = max(r["x"] + r["depth"] for r in result.rows)
    assert result.objective_value == float(max_x)


def test_infeasible_oversized():
    adapter = Container3dAdapter()
    data = {
        "container": [{"width": 10, "height": 10, "depth": 10}],
        "box_types": [
            {"type_id": 1, "width": 50, "height": 50, "depth": 50, "quantity": 1},
        ],
    }
    result = adapter.solve(data, SolveParams(max_time_seconds=10))
    assert result.status == "INFEASIBLE"


def test_generate_container_3d_sample():
    data = generate_container_3d()
    assert len(data["container"]) == 1
    assert len(data["box_types"]) == 5
    assert sum(int(bt["quantity"]) for bt in data["box_types"]) == 50


def test_solve_demo_scale_feasible():
    adapter = Container3dAdapter()
    data = generate_container_3d()
    start = time.perf_counter()
    result = adapter.solve(data, SolveParams(max_time_seconds=30))
    elapsed = time.perf_counter() - start
    assert result.status in ("OPTIMAL", "FEASIBLE")
    assert len(result.rows) == 50
    assert elapsed <= 35


def test_front_free_depth_beats_heuristic():
    adapter = Container3dAdapter()
    data = generate_container_3d()
    result = adapter.solve(data, SolveParams(max_time_seconds=30))
    assert result.status in ("OPTIMAL", "FEASIBLE")
    cd = int(data["container"][0]["depth"])
    max_x = max(r["x"] + r["depth"] for r in result.rows)
    front_free = cd - max_x
    heuristic_max_x = greedy_back_pack_heuristic(data)
    heuristic_front_free = cd - heuristic_max_x
    assert front_free >= heuristic_front_free


def _boxes_overlap(a: dict, b: dict) -> bool:
    return (
        a["x"] < b["x"] + b["depth"]
        and b["x"] < a["x"] + a["depth"]
        and a["y"] < b["y"] + b["width"]
        and b["y"] < a["y"] + a["width"]
        and a["z"] < b["z"] + b["height"]
        and b["z"] < a["z"] + a["height"]
    )


def greedy_back_pack_heuristic(input_data: dict) -> int:
    """Simple back-to-front shelf heuristic (0° only) returning max_occupied_x."""
    c = input_data["container"][0]
    cw, ch, cd = int(c["width"]), int(c["height"]), int(c["depth"])
    boxes = []
    for bt in input_data.get("box_types", []):
        for _ in range(int(bt["quantity"])):
            boxes.append(
                {
                    "width": int(bt["width"]),
                    "height": int(bt["height"]),
                    "depth": int(bt["depth"]),
                }
            )
    boxes.sort(key=lambda b: b["depth"], reverse=True)
    placed: list[dict] = []
    for box in boxes:
        w, h, d = box["width"], box["height"], box["depth"]
        found = False
        for z in range(0, ch - h + 1, h):
            for y in range(0, cw - w + 1, w):
                for x in range(0, cd - d + 1, d):
                    candidate = {"x": x, "y": y, "z": z, "width": w, "height": h, "depth": d}
                    if all(not _boxes_overlap(candidate, p) for p in placed):
                        placed.append(candidate)
                        found = True
                        break
                if found:
                    break
            if found:
                break
        if not found:
            return cd
    return max(p["x"] + p["depth"] for p in placed) if placed else 0
