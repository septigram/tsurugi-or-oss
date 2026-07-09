"""Tests for packing.container_3d domain validation."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.schema_registry import get_registry
from app.solve.input_validation import validate_packing_container_3d, validate_session_input


def _valid_input() -> dict:
    return {
        "container": [{"width": 240, "height": 200, "depth": 600}],
        "box_types": [
            {"type_id": 1, "width": 40, "height": 30, "depth": 50, "quantity": 10, "label": "small"},
            {"type_id": 2, "width": 60, "height": 40, "depth": 80, "quantity": 5, "label": "medium"},
        ],
    }


def test_validate_packing_ok():
    errors = validate_packing_container_3d(_valid_input())
    assert errors == []


def test_validate_packing_container_row_count():
    data = _valid_input()
    data["container"] = []
    errors = validate_packing_container_3d(data)
    assert any(e.code == "validation_error" and e.table == "container" for e in errors)

    data["container"] = [{}, {}]
    errors = validate_packing_container_3d(data)
    assert len([e for e in errors if e.table == "container"]) >= 1


def test_validate_packing_empty_box_types():
    data = _valid_input()
    data["box_types"] = []
    errors = validate_packing_container_3d(data)
    assert any(e.table == "box_types" for e in errors)


def test_validate_packing_invalid_quantity():
    data = _valid_input()
    data["box_types"][0]["quantity"] = 0
    errors = validate_packing_container_3d(data)
    assert any(e.column == "quantity" for e in errors)


def test_validate_packing_oversized_box():
    data = _valid_input()
    data["box_types"] = [
        {"type_id": 99, "width": 500, "height": 500, "depth": 500, "quantity": 1},
    ]
    errors = validate_packing_container_3d(data)
    assert any("収まりません" in e.message for e in errors)


def test_validate_session_input_calls_packing_domain():
    schema = get_registry().require("packing.container_3d")
    repo = MagicMock()
    repo.read_all_input.return_value = _valid_input()
    data, errors = validate_session_input("s1", schema, repo)
    assert errors == []
    assert "container" in data


def test_validate_session_input_packing_domain_error():
    schema = get_registry().require("packing.container_3d")
    repo = MagicMock()
    bad = _valid_input()
    bad["container"] = []
    repo.read_all_input.return_value = bad
    _, errors = validate_session_input("s1", schema, repo)
    assert any(e.code == "missing_required_table" for e in errors)
