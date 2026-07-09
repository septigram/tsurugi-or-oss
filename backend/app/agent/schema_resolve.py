"""Resolve problem_schema_id from LLM input or session context."""

from __future__ import annotations

from app.schema_registry.registry import ProblemSchema, SchemaRegistry


def resolve_problem_schema_id(
    registry: SchemaRegistry,
    raw: str | None,
    session_schema_id: str | None,
) -> tuple[ProblemSchema | None, str | None]:
    """Return (schema, error_json_message). error is set when resolution fails."""
    candidate = (raw or "").strip()

    if not candidate:
        if session_schema_id:
            schema = registry.get(session_schema_id)
            if schema is not None:
                return schema, None
        return None, _format_schema_error(
            "problem_schema が未指定で、セッションにもスキーマが設定されていません。"
            " set_input で入力を登録するか、list_problem_schemas の problem_schema_id を指定してください。",
            registry,
        )

    exact = registry.get(candidate)
    if exact is not None:
        return exact, None

    lowered = candidate.lower()
    by_id = [s for s in registry.list_all() if s.problem_schema_id.lower() == lowered]
    if len(by_id) == 1:
        return by_id[0], None

    by_display = [s for s in registry.list_all() if s.display_name.lower() == lowered]
    if len(by_display) == 1:
        return by_display[0], None

    by_substring = [
        s
        for s in registry.list_all()
        if lowered in s.problem_schema_id.lower() or lowered in s.display_name.lower()
    ]
    if len(by_substring) == 1:
        return by_substring[0], None

    return None, _format_schema_error(
        f"未知の problem_schema: {candidate}",
        registry,
        hints=by_substring[:5],
    )


def _format_schema_error(
    message: str,
    registry: SchemaRegistry,
    hints: list[ProblemSchema] | None = None,
) -> str:
    available = [
        {"problem_schema_id": s.problem_schema_id, "display_name": s.display_name}
        for s in registry.list_all()
    ]
    parts = [message, "利用可能な problem_schema_id:"]
    for item in available:
        parts.append(f"  - {item['problem_schema_id']} ({item['display_name']})")
    if hints:
        parts.append("もしかして:")
        for s in hints:
            parts.append(f"  - {s.problem_schema_id}")
    return "\n".join(parts)
