"""Tests for shared input validation."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.schema_registry import get_registry
from app.solve.input_validation import (
    ValidationError,
    validate_row_columns,
    validate_session_input,
)


def test_validate_session_input_ok():
    schema = get_registry().require("scheduling.interval_job_shop")
    repo = MagicMock()
    repo.read_all_input.return_value = {
        "tasks": [{"task_id": 0}],
        "operations": [{"task_id": 0, "sequence": 0, "resource_id": 0, "duration": 1}],
        "fixed_intervals": [],
        "fixed_assignments": [],
    }
    data, errors = validate_session_input("s1", schema, repo)
    assert not errors
    assert data["tasks"]


def test_validate_session_input_missing_required_table():
    schema = get_registry().require("scheduling.interval_job_shop")
    repo = MagicMock()
    repo.read_all_input.return_value = {
        "tasks": [{"task_id": 0}],
        "operations": [],
    }
    _, errors = validate_session_input("s1", schema, repo)
    assert len(errors) == 1
    assert errors[0].code == "missing_required_table"
    assert errors[0].table == "operations"


def test_validate_row_columns_ok():
    schema = get_registry().require("scheduling.interval_job_shop")
    table = next(t for t in schema.input_tables if t.logical_name == "operations")
    coerced, errors = validate_row_columns(
        {"task_id": 0, "sequence": 0, "resource_id": 1, "duration": 3},
        table,
    )
    assert not errors
    assert coerced["duration"] == 3


def test_validate_row_columns_unknown_column():
    schema = get_registry().require("scheduling.interval_job_shop")
    table = next(t for t in schema.input_tables if t.logical_name == "tasks")
    _, errors = validate_row_columns({"task_id": 0, "bogus": 1}, table)
    assert any(e.code == "unknown_column" for e in errors)


def test_validate_row_columns_missing_required_column():
    schema = get_registry().require("scheduling.interval_job_shop")
    table = next(t for t in schema.input_tables if t.logical_name == "operations")
    _, errors = validate_row_columns({"task_id": 0}, table)
    assert any(e.code == "missing_required_column" for e in errors)


def test_validate_row_columns_type_error():
    schema = get_registry().require("scheduling.interval_job_shop")
    table = next(t for t in schema.input_tables if t.logical_name == "operations")
    _, errors = validate_row_columns(
        {"task_id": "x", "sequence": 0, "resource_id": 0, "duration": 1},
        table,
    )
    assert any(e.code == "type_error" for e in errors)


def test_validation_error_to_dict():
    err = ValidationError(code="missing_required_table", table="tasks", message="empty")
    d = err.to_dict()
    assert d["code"] == "missing_required_table"
    assert d["table"] == "tasks"
