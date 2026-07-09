"""Session input write service for set_input tool."""

from __future__ import annotations

from typing import Any

import tsurugi_dbapi as tsurugi

from app.db.input_repository import SessionInputRepository
from app.db.session_repository import SessionRepository
from app.schema_registry import get_registry
from app.schema_registry.registry import ProblemSchema
from app.solve.input_validation import (
    input_summary,
    validate_row_columns,
    validate_session_input,
)


def normalize_input_mode(mode: str | None) -> str:
    """Map LLM-invented mode names to the supported replace semantics."""
    if mode is None:
        return "replace"
    key = mode.strip().lower().replace("-", "_")
    if not key or key in {
        "replace",
        "data_insert",
        "insert",
        "overwrite",
        "upsert",
        "set",
        "full",
        "update",
    }:
        return "replace"
    return mode.strip()


def set_session_input(
    conn: tsurugi.Connection,
    session_id: str,
    problem_schema_id: str,
    tables: dict[str, list[dict[str, Any]]],
    mode: str = "replace",
) -> dict[str, Any]:
    mode = normalize_input_mode(mode)
    registry = get_registry()
    schema = registry.get(problem_schema_id)
    if schema is None:
        return {
            "status": "schema_error",
            "problem_schema": problem_schema_id,
            "message": f"未知の problem_schema: {problem_schema_id}",
        }

    session_repo = SessionRepository(conn)
    session = session_repo.get_session(session_id)
    if session is None:
        return {
            "status": "session_error",
            "problem_schema": problem_schema_id,
            "message": f"セッションが存在しません: {session_id}",
        }

    input_repo = SessionInputRepository(conn)

    if not session.get("problem_schema_id"):
        session_repo.update_problem_schema(session_id, problem_schema_id, schema)
    elif session["problem_schema_id"] != problem_schema_id:
        return {
            "status": "schema_error",
            "problem_schema": problem_schema_id,
            "message": (
                f"セッションの problem_schema ({session['problem_schema_id']}) と"
                f" 引数 ({problem_schema_id}) が一致しません"
            ),
        }
    else:
        input_repo.create_tables(session_id, schema)

    if mode != "replace":
        return {
            "status": "schema_error",
            "problem_schema": problem_schema_id,
            "message": f"未対応の mode: {mode}",
        }

    for logical_name, rows in tables.items():
        try:
            table_def = _get_table_def(schema, logical_name)
        except KeyError:
            return {
                "status": "column_error",
                "problem_schema": problem_schema_id,
                "errors": [
                    {
                        "code": "unknown_column",
                        "table": logical_name,
                        "message": f"未定義の論理テーブル: {logical_name}",
                    }
                ],
                "input_summary": _summary_after_partial(session_id, schema, input_repo, tables),
            }

        input_repo.delete_all_rows(session_id, logical_name, schema)
        for row in rows:
            coerced, row_errors = validate_row_columns(row, table_def)
            if row_errors:
                return {
                    "status": "column_error",
                    "problem_schema": problem_schema_id,
                    "errors": [e.to_dict() for e in row_errors],
                    "input_summary": _summary_after_partial(session_id, schema, input_repo, tables),
                }
            input_repo.insert_row(session_id, logical_name, schema, coerced)

    input_data, val_errors = validate_session_input(session_id, schema, input_repo)
    summary = input_summary(schema, input_data)

    if val_errors:
        return {
            "status": "validation_error",
            "problem_schema": problem_schema_id,
            "errors": [e.to_dict() for e in val_errors],
            "input_summary": summary,
        }

    return {
        "status": "ok",
        "problem_schema": problem_schema_id,
        "input_summary": summary,
        "message": "入力データを登録し、検証に成功しました。",
    }


def _get_table_def(schema: ProblemSchema, logical_name: str):
    for table in schema.input_tables:
        if table.logical_name == logical_name:
            return table
    raise KeyError(logical_name)


def _summary_after_partial(
    session_id: str,
    schema: ProblemSchema,
    input_repo: SessionInputRepository,
    tables: dict[str, list[dict[str, Any]]],
) -> dict[str, int]:
    data = input_repo.read_all_input(session_id, schema)
    for name, rows in tables.items():
        if name not in data:
            data[name] = []
    return input_summary(schema, data)
