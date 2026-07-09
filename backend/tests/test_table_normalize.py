"""Tests for LLM table payload normalization."""

from __future__ import annotations

from app.agent.table_normalize import normalize_tables_payload
from app.schema_registry import get_registry


def test_normalize_rows_array_format():
    schema = get_registry().require("routing.basic_vrp")
    raw = {
        "nodes": {
            "rows": [
                [0, "デポ", 50, 50, 0],
                [1, "node-1", 92, 17, 2],
            ]
        }
    }
    tables = normalize_tables_payload(raw, schema)
    assert tables["nodes"][0] == {
        "node_id": 0,
        "name": "デポ",
        "x": 50,
        "y": 50,
        "demand": 0,
    }
    assert tables["nodes"][1]["node_id"] == 1


def test_normalize_dict_rows_format():
    schema = get_registry().require("routing.basic_vrp")
    raw = {
        "vehicles": [
            {"vehicle_id": 0, "capacity": 20, "depot_node_id": 0},
        ]
    }
    tables = normalize_tables_payload(raw, schema)
    assert tables["vehicles"][0]["capacity"] == 20
