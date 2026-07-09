"""Tests for tool output extraction."""

from __future__ import annotations

import json

from langchain_core.messages import AIMessage, ToolMessage

from app.agent.tool_output import (
    append_unique_text,
    extract_ai_message_text,
    extract_tool_output_text,
    parse_tool_json,
)
from app.agent.agent_service import _build_empty_response_fallback


def test_extract_from_tool_message():
    payload = {"status": "ok", "problem_schema": "routing.basic_vrp"}
    msg = ToolMessage(content=json.dumps(payload), tool_call_id="call-1")
    text = extract_tool_output_text(msg)
    parsed = parse_tool_json(msg)
    assert parsed is not None
    assert parsed["status"] == "ok"
    assert parsed["problem_schema"] == "routing.basic_vrp"
    assert "status" in text


def test_extract_from_plain_string():
    raw = '{"status": "validation_error", "errors": []}'
    assert parse_tool_json(raw) == {"status": "validation_error", "errors": []}


def test_extract_ai_message_text():
    msg = AIMessage(content="こんにちは")
    assert extract_ai_message_text(msg) == "こんにちは"


def test_append_unique_text_delta():
    acc, delta = append_unique_text("hello", "hello world")
    assert acc == "hello world"
    assert delta == " world"


def test_empty_response_fallback_after_schema_only():
    text = _build_empty_response_fallback(["get_input_schema"], False)
    assert "set_input" in text


def test_empty_response_fallback_after_failed_set_input():
    text = _build_empty_response_fallback(["set_input"], False)
    assert "成功しませんでした" in text
