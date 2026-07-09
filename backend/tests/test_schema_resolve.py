"""Tests for problem_schema resolution."""

from __future__ import annotations

from app.agent.schema_resolve import resolve_problem_schema_id
from app.schema_registry import get_registry


def test_resolve_from_session_when_raw_empty():
    registry = get_registry()
    schema, err = resolve_problem_schema_id(registry, "", "routing.basic_vrp")
    assert err is None
    assert schema is not None
    assert schema.problem_schema_id == "routing.basic_vrp"


def test_resolve_exact_id():
    registry = get_registry()
    schema, err = resolve_problem_schema_id(registry, "routing.basic_vrp", None)
    assert err is None
    assert schema.problem_schema_id == "routing.basic_vrp"


def test_resolve_case_insensitive():
    registry = get_registry()
    schema, err = resolve_problem_schema_id(registry, "ROUTING.BASIC_VRP", None)
    assert err is None
    assert schema.problem_schema_id == "routing.basic_vrp"


def test_resolve_substring_vrp():
    registry = get_registry()
    schema, err = resolve_problem_schema_id(registry, "vrp", None)
    assert err is None
    assert schema.problem_schema_id == "routing.basic_vrp"


def test_resolve_unknown_returns_error():
    registry = get_registry()
    schema, err = resolve_problem_schema_id(registry, "VRP_SCHEMA", None)
    assert schema is None
    assert err is not None
    assert "VRP_SCHEMA" in err
    assert "routing.basic_vrp" in err
