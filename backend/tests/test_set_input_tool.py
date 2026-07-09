"""Tests for set_input tool and input service."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.agent.input_service import normalize_input_mode, set_session_input
from app.schema_registry import get_registry


def _mock_conn():
    return MagicMock()


def test_normalize_input_mode_aliases():
    assert normalize_input_mode("DATA_INSERT") == "replace"
    assert normalize_input_mode("insert") == "replace"
    assert normalize_input_mode("") == "replace"
    assert normalize_input_mode("replace") == "replace"
    assert normalize_input_mode("append") == "append"


@patch("app.agent.input_service.SessionRepository")
@patch("app.agent.input_service.SessionInputRepository")
def test_set_session_input_ok(mock_input_repo_cls, mock_session_repo_cls):
    schema = get_registry().require("scheduling.interval_job_shop")
    mock_session_repo = mock_session_repo_cls.return_value
    mock_session_repo.get_session.return_value = {
        "session_id": "s1",
        "problem_schema_id": schema.problem_schema_id,
    }
    mock_input_repo = mock_input_repo_cls.return_value
    mock_input_repo.read_all_input.return_value = {
        "tasks": [{"task_id": 0}],
        "operations": [{"task_id": 0, "sequence": 0, "resource_id": 0, "duration": 1}],
        "fixed_intervals": [],
        "fixed_assignments": [],
    }

    tables = {
        "tasks": [{"task_id": 0}],
        "operations": [{"task_id": 0, "sequence": 0, "resource_id": 0, "duration": 1}],
    }
    result = set_session_input(_mock_conn(), "s1", schema.problem_schema_id, tables)
    assert result["status"] == "ok"
    assert result["input_summary"]["tasks"] == 1
    mock_input_repo.delete_all_rows.assert_called()
    mock_input_repo.insert_row.assert_called()


@patch("app.agent.input_service.SessionRepository")
@patch("app.agent.input_service.SessionInputRepository")
def test_set_session_input_validation_error(mock_input_repo_cls, mock_session_repo_cls):
    schema = get_registry().require("scheduling.interval_job_shop")
    mock_session_repo = mock_session_repo_cls.return_value
    mock_session_repo.get_session.return_value = {
        "session_id": "s1",
        "problem_schema_id": schema.problem_schema_id,
    }
    mock_input_repo = mock_input_repo_cls.return_value
    mock_input_repo.read_all_input.return_value = {
        "tasks": [{"task_id": 0}],
        "operations": [],
        "fixed_intervals": [],
        "fixed_assignments": [],
    }

    result = set_session_input(
        _mock_conn(),
        "s1",
        schema.problem_schema_id,
        {"tasks": [{"task_id": 0}]},
    )
    assert result["status"] == "validation_error"
    assert result["errors"][0]["code"] == "missing_required_table"


@patch("app.agent.input_service.SessionRepository")
def test_set_session_input_schema_error(mock_session_repo_cls):
    mock_session_repo = mock_session_repo_cls.return_value
    mock_session_repo.get_session.return_value = {"session_id": "s1", "problem_schema_id": "x"}
    result = set_session_input(_mock_conn(), "s1", "unknown.schema", {"tasks": []})
    assert result["status"] == "schema_error"


@patch("app.agent.input_service.SessionRepository")
@patch("app.agent.input_service.SessionInputRepository")
def test_set_session_input_column_error(mock_input_repo_cls, mock_session_repo_cls):
    schema = get_registry().require("scheduling.interval_job_shop")
    mock_session_repo = mock_session_repo_cls.return_value
    mock_session_repo.get_session.return_value = {
        "session_id": "s1",
        "problem_schema_id": schema.problem_schema_id,
    }
    result = set_session_input(
        _mock_conn(),
        "s1",
        schema.problem_schema_id,
        {"tasks": [{"task_id": 0, "unknown_col": 1}]},
    )
    assert result["status"] == "column_error"
    assert any(e["code"] == "unknown_column" for e in result["errors"])


@patch("app.agent.input_service.SessionRepository")
def test_set_session_input_session_error(mock_session_repo_cls):
    mock_session_repo = mock_session_repo_cls.return_value
    mock_session_repo.get_session.return_value = None
    schema_id = get_registry().require("scheduling.interval_job_shop").problem_schema_id
    result = set_session_input(_mock_conn(), "missing", schema_id, {})
    assert result["status"] == "session_error"


def test_build_tools_includes_set_input():
    from app.agent.tools import build_tools

    names = [t.name for t in build_tools("test-session")]
    assert "set_input" in names
    assert len(names) == 8


@patch("app.agent.tools.get_connection")
@patch("app.agent.tools.run_solve")
def test_solve_tool_schema_error_no_exception(mock_run_solve, mock_get_connection):
    from app.agent.tools import build_tools

    mock_conn = MagicMock()
    mock_get_connection.return_value.__enter__ = MagicMock(return_value=mock_conn)
    mock_get_connection.return_value.__exit__ = MagicMock(return_value=False)
    mock_conn.cursor = MagicMock()

    session_repo = MagicMock()
    session_repo.get_session.return_value = {"session_id": "s1", "problem_schema_id": None}
    with patch("app.agent.tools.SessionRepository", return_value=session_repo):
        tools = {t.name: t for t in build_tools("s1")}
        out = tools["solve"].invoke({"problem_schema": "VRP_SCHEMA"})
    import json

    parsed = json.loads(out)
    assert parsed["status"] == "schema_error"
    mock_run_solve.assert_not_called()


@patch("app.agent.tools.get_connection")
@patch("app.agent.tools.run_solve")
def test_solve_tool_uses_session_schema_when_omitted(mock_run_solve, mock_get_connection):
    from app.agent.tools import build_tools
    from app.models.solve import SolveResponse

    mock_run_solve.return_value = SolveResponse(
        run_id="r1",
        status="OPTIMAL",
        objective_value=10.0,
        solution_type="route_2d",
        problem_schema="routing.basic_vrp",
        solver="cp_sat",
        rows=[],
    )
    mock_conn = MagicMock()
    mock_get_connection.return_value.__enter__ = MagicMock(return_value=mock_conn)
    mock_get_connection.return_value.__exit__ = MagicMock(return_value=False)

    session_repo = MagicMock()
    session_repo.get_session.return_value = {
        "session_id": "s1",
        "problem_schema_id": "routing.basic_vrp",
    }
    with patch("app.agent.tools.SessionRepository", return_value=session_repo):
        tools = {t.name: t for t in build_tools("s1")}
        out = tools["solve"].invoke({})
    import json

    parsed = json.loads(out)
    assert parsed["run_id"] == "r1"
    mock_run_solve.assert_called_once()
    assert mock_run_solve.call_args.kwargs["problem_schema_id"] == "routing.basic_vrp"
