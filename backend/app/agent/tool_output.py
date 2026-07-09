"""Helpers for LangGraph agent event handling."""

from __future__ import annotations

import json
from typing import Any


def extract_tool_output_text(output: Any) -> str:
    """Normalize LangGraph on_tool_end output to a JSON string."""
    if output is None:
        return ""
    if isinstance(output, str):
        return output
    if isinstance(output, dict):
        content = output.get("content")
        if isinstance(content, str):
            return content
        return json.dumps(output, ensure_ascii=False)
    content = getattr(output, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "".join(parts)
    return str(output)


def parse_tool_json(output: Any) -> dict[str, Any] | None:
    text = extract_tool_output_text(output).strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def extract_ai_message_text(output: Any) -> str:
    """Extract visible assistant text from on_chat_model_end output."""
    if output is None:
        return ""
    if isinstance(output, str):
        return output
    if isinstance(output, dict):
        content = output.get("content")
        if isinstance(content, str):
            return content
    content = getattr(output, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "".join(parts)
    return ""


def append_unique_text(accumulated: str, new_text: str) -> tuple[str, str]:
    """Append new_text to accumulated, returning (updated, delta_for_stream)."""
    if not new_text:
        return accumulated, ""
    if not accumulated:
        return new_text, new_text
    if new_text.startswith(accumulated):
        delta = new_text[len(accumulated) :]
        return new_text, delta
    if accumulated.endswith(new_text):
        return accumulated, ""
    return accumulated + new_text, new_text
