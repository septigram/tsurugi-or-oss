"""Tests for widget payload builder."""

from __future__ import annotations

from app.solve.widget_builder import build_widget_payload


def test_build_packing_3d_payload():
    input_data = {
        "container": [{"width": 240, "height": 200, "depth": 600}],
        "box_types": [
            {"type_id": 1, "width": 40, "height": 30, "depth": 50, "quantity": 1, "label": "small"},
        ],
    }
    rows = [
        {
            "box_id": 0,
            "type_id": 1,
            "x": 0,
            "y": 0,
            "z": 0,
            "width": 50,
            "height": 30,
            "depth": 40,
        },
    ]
    meta = {"run_id": "r1", "status": "OPTIMAL", "solver": "cp_sat"}
    payload = build_widget_payload("packing_3d", rows, input_data, meta)
    assert payload["solution_type"] == "packing_3d"
    assert payload["container"]["depth"] == 600
    assert len(payload["boxes"]) == 1
    assert payload["boxes"][0]["label"] == "small"
    assert payload["metrics"]["packed_count"] == 1
    assert payload["metrics"]["front_free_depth"] == 600 - 40
    assert payload["meta"] == meta
