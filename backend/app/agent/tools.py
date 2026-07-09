"""LangGraph agent tools."""

from __future__ import annotations

import json
from typing import Any

from langchain_core.tools import tool

from app.agent.input_service import normalize_input_mode, set_session_input
from app.agent.table_normalize import normalize_tables_payload
from app.agent.schema_resolve import resolve_problem_schema_id
from app.db import get_connection
from app.db.memo_repository import MemoRepository
from app.db.session_repository import SessionRepository
from app.db.solution_repository import SolutionRepository
from app.log_buffer import log_event
from app.models.solve import SolveParams
from app.schema_registry import get_registry
from app.solve.pipeline import run_solve


def build_tools(session_id: str) -> list:
    registry = get_registry()

    def _session_schema_id() -> str | None:
        with get_connection() as conn:
            session = SessionRepository(conn).get_session(session_id)
        if session is None:
            return None
        return session.get("problem_schema_id")

    def _resolve_schema(raw: str | None) -> tuple[Any | None, dict[str, Any] | None]:
        schema, err_msg = resolve_problem_schema_id(registry, raw, _session_schema_id())
        if schema is None:
            return None, {
                "status": "schema_error",
                "message": err_msg,
            }
        return schema, None

    @tool
    def list_problem_schemas() -> str:
        """登録済み問題スキーマと説明の一覧を返す。"""
        schemas = registry.list_all()
        return json.dumps(
            [
                {
                    "problem_schema_id": s.problem_schema_id,
                    "display_name": s.display_name,
                    "description": s.description,
                    "default_solver": s.default_solver,
                    "solution_type": s.solution_type,
                }
                for s in schemas
            ],
            ensure_ascii=False,
        )

    @tool
    def get_input_schema(problem_schema_id: str) -> str:
        """問題スキーマの入力テーブル・列定義を返す。"""
        schema = registry.get(problem_schema_id)
        if schema is None:
            return json.dumps({"error": "not found"})
        return json.dumps(
            {
                "problem_schema_id": schema.problem_schema_id,
                "input_tables": [
                    {
                        "logical_name": t.logical_name,
                        "required": t.required,
                        "columns": [{"name": c.name, "type": c.type} for c in t.columns],
                    }
                    for t in schema.input_tables
                ],
            },
            ensure_ascii=False,
        )

    @tool
    def set_input(
        tables: Any,
        problem_schema: str = "",
        mode: str = "replace",
    ) -> str:
        """問題スキーマに従いセッション入力を一括登録する。tables は論理テーブル名→行リスト（各行は列名→値の dict）。mode は省略可（常に全置換）。problem_schema 省略時はセッション設定を使用。"""
        try:
            mode = normalize_input_mode(mode)
            schema, err = _resolve_schema(problem_schema)
            if err is not None:
                return json.dumps({**err, "problem_schema": problem_schema or None}, ensure_ascii=False)
            assert schema is not None
            resolved_id = schema.problem_schema_id
            normalized_tables = normalize_tables_payload(tables, schema)
            log_event(
                "tool_set_input",
                session_id=session_id,
                problem_schema=resolved_id,
                mode=mode,
                tables=list(normalized_tables.keys()),
            )
            with get_connection() as conn:
                result = set_session_input(conn, session_id, resolved_id, normalized_tables, mode)
            if result.get("status") == "validation_error":
                log_event(
                    "tool_set_input_validation_error",
                    session_id=session_id,
                    problem_schema=resolved_id,
                    errors=str(result.get("errors", []))[:500],
                )
            else:
                log_event(
                    "tool_set_input_done",
                    session_id=session_id,
                    status=result.get("status"),
                    input_summary=result.get("input_summary"),
                )
            return json.dumps(result, ensure_ascii=False)
        except Exception as exc:
            log_event(
                "tool_set_input_error",
                session_id=session_id,
                error=str(exc),
                error_type=type(exc).__name__,
            )
            return json.dumps(
                {
                    "status": "tool_error",
                    "problem_schema": problem_schema or None,
                    "message": str(exc),
                },
                ensure_ascii=False,
            )

    @tool
    def solve(solver: str = "", max_time_seconds: int = 30, problem_schema: str = "") -> str:
        """汎用求解を実行する。problem_schema 省略時はセッションに紐づくスキーマを使用。"""
        schema, err = _resolve_schema(problem_schema)
        if err is not None:
            log_event(
                "tool_solve_error",
                session_id=session_id,
                problem_schema=problem_schema or "(session)",
                error=err.get("message", "")[:300],
            )
            return json.dumps({**err, "problem_schema": problem_schema or None}, ensure_ascii=False)

        assert schema is not None
        resolved_id = schema.problem_schema_id
        log_event(
            "tool_solve",
            session_id=session_id,
            problem_schema=resolved_id,
            solver=solver or "(default)",
            max_time_seconds=max_time_seconds,
        )
        try:
            result = run_solve(
                session_id=session_id,
                problem_schema_id=resolved_id,
                solver=solver or None,
                params=SolveParams(max_time_seconds=max_time_seconds),
            )
        except Exception as exc:
            log_event(
                "tool_solve_error",
                session_id=session_id,
                problem_schema=resolved_id,
                error=str(exc),
            )
            return json.dumps(
                {
                    "status": "solve_error",
                    "problem_schema": resolved_id,
                    "message": str(exc),
                },
                ensure_ascii=False,
            )
        payload = {
            "run_id": result.run_id,
            "status": result.status,
            "problem_schema": resolved_id,
            "objective_value": result.objective_value,
            "solution_type": result.solution_type,
            "row_count": len(result.rows),
        }
        log_event("tool_solve_done", session_id=session_id, **payload)
        return json.dumps(payload, ensure_ascii=False)

    @tool
    def get_solution(run_id: str) -> str:
        """求解結果を取得する。"""
        with get_connection() as conn:
            repo = SolutionRepository(conn)
            result = repo.get_run(session_id, run_id)
        if result is None:
            return json.dumps({"error": "not found"})
        return json.dumps(
            {
                "run_id": result.run_id,
                "status": result.status,
                "objective_value": result.objective_value,
                "rows": result.rows[:50],
            },
            ensure_ascii=False,
        )

    @tool
    def save_memo(keyword: str, body: str) -> str:
        """キーワードと本文でメモを保存する（セッション横断）。"""
        with get_connection() as conn:
            repo = MemoRepository(conn)
            memo = repo.upsert_memo(keyword, body)
        return json.dumps(memo, ensure_ascii=False)

    @tool
    def get_memo(keyword: str) -> str:
        """キーワードでメモ本文を取得する。"""
        with get_connection() as conn:
            repo = MemoRepository(conn)
            memo = repo.get_memo(keyword)
        if memo is None:
            return json.dumps({"error": "not found"})
        return json.dumps(memo, ensure_ascii=False)

    @tool
    def list_memos(prefix: str = "") -> str:
        """登録済みメモキーワード一覧を返す。"""
        with get_connection() as conn:
            repo = MemoRepository(conn)
            keywords = repo.list_keywords(prefix or None)
        return json.dumps({"keywords": keywords}, ensure_ascii=False)

    return [
        list_problem_schemas,
        get_input_schema,
        set_input,
        solve,
        get_solution,
        save_memo,
        get_memo,
        list_memos,
    ]
