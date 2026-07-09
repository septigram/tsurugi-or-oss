"""Tests for session context and agent continuation logic."""

from __future__ import annotations

from unittest.mock import patch

from app.agent.session_context import (
    build_session_context,
    conversation_has_actionable_input,
    format_input_tables_summary,
    should_continue_agent_round,
    user_message_has_tabular_data,
)
from app.schema_registry import get_registry


def test_format_input_tables_summary():
    schema = get_registry().require("routing.basic_vrp")
    lines = format_input_tables_summary(schema)
    assert any("nodes" in line for line in lines)
    assert any("vehicles" in line for line in lines)
    assert any("node_id(int)" in line for line in lines)


@patch("app.agent.session_context.get_session_input_state")
def test_build_session_context_includes_input_tables(mock_state):
    mock_state.return_value = {
        "exists": True,
        "problem_schema_id": "routing.basic_vrp",
        "input_complete": False,
        "row_counts": {"nodes": 0, "vehicles": 0},
        "validation_errors": [],
        "input_tables_summary": [
            "  - nodes [必須]: node_id(int), name(string), x(float), y(float), demand(int)",
            "  - vehicles [必須]: vehicle_id(int), capacity(int), depot_node_id(int)",
        ],
    }
    text = build_session_context("s1")
    assert "input_tables" in text
    assert "nodes" in text
    assert "vehicles" in text


def test_user_message_has_tabular_data():
    text = "node_id\tname\tx\ty\ndemand\n0\tデポ\t50\t50\t0"
    assert user_message_has_tabular_data(text) is True


def test_user_message_plain_question():
    assert user_message_has_tabular_data("どうなりましたか？") is False


def test_conversation_has_actionable_input():
    messages = [
        {"role": "user", "content": "node_id\tname\n0\ta"},
        {"role": "assistant", "content": "確認します"},
    ]
    assert conversation_has_actionable_input(messages) is True


@patch("app.agent.session_context.get_session_input_state")
def test_should_continue_after_schema_only(mock_state):
    mock_state.return_value = {
        "exists": True,
        "problem_schema_id": "routing.basic_vrp",
        "input_complete": False,
        "row_counts": {},
        "validation_errors": [],
        "input_tables_summary": ["  - nodes [必須]: node_id(int)"],
    }
    messages = [{"role": "user", "content": "node_id\tname\n0\ta"}]
    cont, nudge = should_continue_agent_round(
        "s1",
        ["get_input_schema"],
        set_input_succeeded=False,
        messages=messages,
        round_index=0,
        max_rounds=3,
    )
    assert cont is True
    assert "set_input" in nudge
    assert "input_tables" in nudge or "省略可" in nudge


@patch("app.agent.session_context.get_session_input_state")
def test_should_not_continue_when_input_complete(mock_state):
    mock_state.return_value = {
        "exists": True,
        "problem_schema_id": "routing.basic_vrp",
        "input_complete": True,
        "row_counts": {"nodes": 5, "vehicles": 3},
        "validation_errors": [],
    }
    cont, _ = should_continue_agent_round(
        "s1",
        ["get_input_schema"],
        set_input_succeeded=False,
        messages=[{"role": "user", "content": "node_id\tname"}],
        round_index=0,
        max_rounds=3,
    )
    assert cont is False


@patch("app.agent.session_context.get_session_input_state")
def test_should_continue_on_status_followup(mock_state):
    mock_state.return_value = {
        "exists": True,
        "problem_schema_id": "routing.basic_vrp",
        "input_complete": False,
        "row_counts": {"nodes": 0, "vehicles": 0},
        "validation_errors": [{"message": "必須テーブル nodes に行がありません"}],
    }
    messages = [
        {"role": "user", "content": "node_id\tname\n0\ta"},
        {"role": "assistant", "content": "登録します"},
        {"role": "user", "content": "どうなりましたか？"},
    ]
    cont, nudge = should_continue_agent_round(
        "s1",
        ["list_problem_schemas"],
        set_input_succeeded=False,
        messages=messages,
        round_index=0,
        max_rounds=3,
    )
    assert cont is True
    assert "未登録" in nudge or "set_input" in nudge
