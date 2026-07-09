"""Session state summary for agent prompts and continuation logic."""

from __future__ import annotations

import re
from typing import Any

from app.db import get_connection
from app.db.input_repository import SessionInputRepository
from app.db.session_repository import SessionRepository
from app.schema_registry import get_registry
from app.schema_registry.registry import ProblemSchema
from app.solve.input_validation import input_summary, validate_session_input

_TABULAR_HINT = re.compile(
    r"(node_id|vehicle_id|task_id|job_id).*(?:\t|\|)|"
    r"(?:\t|\|).*(?:\t|\|)",
    re.IGNORECASE | re.DOTALL,
)


def user_message_has_tabular_data(text: str) -> bool:
    if not text.strip():
        return False
    if _TABULAR_HINT.search(text):
        return True
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) >= 3 and any("\t" in ln for ln in lines):
        return True
    return False


def conversation_has_actionable_input(messages: list[dict[str, str]]) -> bool:
    for msg in messages:
        if msg.get("role") == "user" and user_message_has_tabular_data(msg.get("content", "")):
            return True
    return False


def format_input_tables_summary(schema: ProblemSchema) -> list[str]:
    lines: list[str] = []
    for table in schema.input_tables:
        columns = ", ".join(f"{col.name}({col.type})" for col in table.columns)
        required = "必須" if table.required else "任意"
        lines.append(f"  - {table.logical_name} [{required}]: {columns}")
    return lines


def get_session_input_state(session_id: str) -> dict[str, Any]:
    with get_connection() as conn:
        session = SessionRepository(conn).get_session(session_id)
        if session is None:
            return {"exists": False}

        schema_id = session.get("problem_schema_id")
        if not schema_id:
            return {
                "exists": True,
                "problem_schema_id": None,
                "input_complete": False,
                "row_counts": {},
                "validation_errors": [],
            }

        schema = get_registry().get(schema_id)
        if schema is None:
            return {
                "exists": True,
                "problem_schema_id": schema_id,
                "input_complete": False,
                "row_counts": {},
                "validation_errors": [{"message": f"未知のスキーマ: {schema_id}"}],
                "input_tables_summary": [],
            }

        input_repo = SessionInputRepository(conn)
        input_data = input_repo.read_all_input(session_id, schema)
        counts = input_summary(schema, input_data)
        _, errors = validate_session_input(session_id, schema, input_repo)
        return {
            "exists": True,
            "problem_schema_id": schema_id,
            "input_complete": not errors,
            "row_counts": counts,
            "validation_errors": [e.to_dict() for e in errors],
            "input_tables_summary": format_input_tables_summary(schema),
        }


def build_session_context(session_id: str) -> str:
    state = get_session_input_state(session_id)
    if not state.get("exists"):
        return "【セッション状態】セッションが見つかりません。"

    lines = ["【セッション状態（サーバ真値。会話履歴より優先）】"]
    schema_id = state.get("problem_schema_id")
    if not schema_id:
        lines.append("problem_schema_id: 未設定")
        lines.append("入力登録: なし")
        return "\n".join(lines)

    lines.append(f"problem_schema_id: {schema_id}")
    table_lines = state.get("input_tables_summary") or []
    if table_lines:
        lines.append("input_tables（set_input の tables キーと各行の列名はここを使う）:")
        lines.extend(table_lines)
    counts = state.get("row_counts") or {}
    if counts:
        summary = ", ".join(f"{name}={count}行" for name, count in counts.items())
        lines.append(f"入力行数: {summary}")
    else:
        lines.append("入力行数: 0（未登録）")

    if state.get("input_complete"):
        lines.append("入力検証: OK（set_input 済み）")
    else:
        errors = state.get("validation_errors") or []
        if errors:
            msgs = "; ".join(e.get("message", "") for e in errors[:3])
            lines.append(f"入力検証: 未完了（{msgs}）")
        else:
            lines.append("入力検証: 未完了")
    return "\n".join(lines)


def should_continue_agent_round(
    session_id: str,
    tools_called: list[str],
    set_input_succeeded: bool,
    messages: list[dict[str, str]],
    round_index: int,
    max_rounds: int,
) -> tuple[bool, str]:
    if round_index >= max_rounds - 1:
        return False, ""
    if set_input_succeeded:
        return False, ""

    state = get_session_input_state(session_id)
    if state.get("input_complete"):
        return False, ""

    has_data = conversation_has_actionable_input(messages)
    last_user = next(
        (m.get("content", "") for m in reversed(messages) if m.get("role") == "user"),
        "",
    )
    is_status_followup = bool(last_user.strip()) and not user_message_has_tabular_data(last_user)

    if "set_input" not in tools_called and (has_data or is_status_followup):
        table_lines = state.get("input_tables_summary") or []
        tables_hint = ""
        if table_lines:
            tables_hint = (
                "セッション状態の input_tables に記載の logical_name と列名を使って "
                "set_input を呼んでください（get_input_schema は省略可）。\n"
            )
        if "get_input_schema" in tools_called:
            return True, (
                "【システム】get_input_schema は完了済みです。"
                f"{tables_hint}"
                "ユーザが送ったデータを使い、今すぐ set_input を呼んで登録してください。"
                "「これから登録します」「お待ちください」など説明だけで終わらず、"
                "同一ターン内で set_input を実行してから完了報告を書いてください。"
            )
        return True, (
            "【システム】入力データはまだ未登録です。"
            f"{tables_hint}"
            "ユーザメッセージのデータを使って set_input を呼んでください。"
            "説明だけでターンを終えないでください。"
        )

    if has_data and "set_input" in tools_called and not set_input_succeeded:
        return True, (
            "【システム】set_input は呼ばれましたが登録に成功していません。"
            "ツール結果の errors を確認し、修正して set_input を再実行してください。"
        )

    return False, ""
