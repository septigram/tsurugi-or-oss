"""LangGraph agent service."""

from __future__ import annotations

import json
import os
import time
from typing import Any, AsyncIterator

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.prebuilt import create_react_agent

from app.agent.ai_model_service import AiModelService
from app.agent.tool_output import (
    append_unique_text,
    extract_ai_message_text,
    extract_tool_output_text,
    parse_tool_json,
)
from app.agent.session_context import (
    build_session_context,
    get_session_input_state,
    should_continue_agent_round,
)
from app.agent.tools import build_tools
from app.db import get_connection
from app.db.solution_repository import SolutionRepository
from app.log_buffer import log_event

SYSTEM_PROMPT = """あなたは組合せ最適化 PoC のアシスタントです。
問題スキーマ ID は list_problem_schemas が返す problem_schema_id をそのまま使う（独自の略称は作らない）。
set_input / solve で problem_schema を省略した場合、セッションに設定済みのスキーマが使われる。
入力不足時は get_input_schema に基づきユーザーに質問してください。
入力データの登録・更新には set_input を使う。
【セッション状態】に input_tables が記載されている場合、その logical_name と列名を set_input に使う（get_input_schema は省略可）。
problem_schema_id 未設定のときのみ list_problem_schemas / get_input_schema で確認する。
set_input の tables のキーは input_tables[].logical_name をそのまま使う（推測・独自名は使わない）。
各行は dict とし、キーは columns[].name に合わせる。rows 配列や2次元配列形式は使わない。
set_input の mode は省略するか "replace" のみ（DATA_INSERT 等は使わない）。
ユーザが表形式・箇条書きで具体値を送った場合は、セッション状態の input_tables を参照して set_input を呼ぶ。
「これから登録します」「お待ちください」「スキーマを取得します」だけでターンを終えない。説明の前に set_input ツールを呼ぶ。
ユーザ向けの完了報告は set_input が ok を返した後にのみ書く。登録前に未来形の約束だけを返すのは禁止。
各応答では必ず日本語で1文以上、ユーザ向けの説明を書く（ツール呼び出しだけで終えない）。
set_input が validation_error を返した場合は errors の内容を要約し、ユーザーに不足・誤りの修正を依頼する。
set_input が成功した場合は solve を呼ばず、ProblemPreviewWidget で内容を確認してもらい、
ユーザーが求解ボタンを押すよう案内する。ユーザーが明示的に求解を依頼した場合のみ solve を呼ぶ。
schema_error や solve_error が返った場合は message を読んで正しい problem_schema_id で再試行する。
求解後は objective_value 等の KPI を日本語で要約してください。
長い議論は save_memo でメモに残し、新しいセッションでは get_memo で復元できます。
"""


class AgentService:
    def __init__(self) -> None:
        self._model_service = AiModelService()

    def is_available(self) -> bool:
        return self._model_service.is_llm_configured()

    def _create_llm(self, provider: str | None, model: str | None):
        prov = provider or os.getenv("LLM_PROVIDER", "openai")
        mdl = model or os.getenv("LLM_DEFAULT_MODEL", "gpt-4o-mini")
        if prov == "ollama":
            from langchain_ollama import ChatOllama

            base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
            return ChatOllama(base_url=base, model=mdl)
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=mdl, api_key=os.getenv("OPENAI_API_KEY"))

    async def stream_chat(
        self,
        session_id: str,
        messages: list[dict[str, str]],
        llm_provider: str | None = None,
        model: str | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        start = time.perf_counter()
        log_event(
            "chat_request",
            session_id=session_id,
            message_count=len(messages),
            message_preview=messages[-1].get("content", "")[:120] if messages else "",
            llm_provider=llm_provider,
            model=model,
        )
        llm = self._create_llm(llm_provider, model)
        tools = build_tools(session_id)
        agent = create_react_agent(llm, tools)

        session_context = build_session_context(session_id)
        lc_messages = [SystemMessage(content=f"{SYSTEM_PROMPT}\n\n{session_context}")]
        for m in messages:
            if m["role"] == "user":
                lc_messages.append(HumanMessage(content=m["content"]))
            elif m["role"] == "assistant" and m.get("content"):
                lc_messages.append(AIMessage(content=m["content"]))

        full_text = ""
        llm_calls = 0
        solve_start: float | None = None
        tools_called: list[str] = []
        set_input_succeeded = False
        preview_emitted = False
        max_agent_rounds = 3
        try:
            for round_index in range(max_agent_rounds):
                round_text = ""
                async for event in agent.astream_events(
                    {"messages": lc_messages},
                    version="v2",
                    config={"recursion_limit": 25},
                ):
                    kind = event.get("event")
                    if kind == "on_chat_model_stream":
                        chunk = event.get("data", {}).get("chunk")
                        if chunk and hasattr(chunk, "content") and chunk.content:
                            chunk_text = chunk.content
                            if isinstance(chunk_text, list):
                                chunk_text = extract_ai_message_text(chunk)
                            if isinstance(chunk_text, str) and chunk_text:
                                round_text, delta = append_unique_text(round_text, chunk_text)
                                if delta:
                                    full_text, stream_delta = append_unique_text(full_text, delta)
                                    if stream_delta:
                                        yield {"event": "token", "data": {"content": stream_delta}}
                    elif kind == "on_chat_model_end":
                        llm_calls += 1
                        end_text = extract_ai_message_text(event.get("data", {}).get("output"))
                        if end_text:
                            round_text, delta = append_unique_text(round_text, end_text)
                            if delta:
                                full_text, stream_delta = append_unique_text(full_text, delta)
                                if stream_delta:
                                    yield {"event": "token", "data": {"content": stream_delta}}
                    elif kind == "on_tool_start":
                        tool_name = event.get("name", "")
                        if tool_name and round_text:
                            if full_text.endswith(round_text):
                                full_text = full_text[: -len(round_text)]
                            round_text = ""
                            yield {"event": "replace", "data": {"content": full_text}}
                        tools_called.append(tool_name)
                        tool_input = event.get("data", {}).get("input", {})
                        log_event(
                            "mcp_tool_start",
                            session_id=session_id,
                            tool_name=tool_name,
                            tool_input_preview=str(tool_input)[:300],
                        )
                        if tool_name == "solve":
                            solve_start = time.perf_counter()
                    elif kind == "on_tool_end":
                        tool_name = event.get("name", "")
                        output = event.get("data", {}).get("output", "")
                        output_text = extract_tool_output_text(output)
                        log_event(
                            "mcp_tool",
                            session_id=session_id,
                            tool_name=tool_name,
                            response_preview=output_text[:500],
                        )
                        if tool_name == "set_input":
                            parsed = parse_tool_json(output)
                            if parsed is None:
                                log_event(
                                    "tool_set_input_parse_error",
                                    session_id=session_id,
                                    output_preview=output_text[:300],
                                )
                            elif parsed.get("status") == "ok":
                                set_input_succeeded = True
                                log_event(
                                    "tool_set_input_done",
                                    session_id=session_id,
                                    input_summary=parsed.get("input_summary"),
                                )
                                if not preview_emitted and parsed.get("problem_schema"):
                                    preview_emitted = True
                                    log_event(
                                        "chat_preview_sse",
                                        session_id=session_id,
                                        problem_schema_id=parsed.get("problem_schema"),
                                        source="tool_end",
                                    )
                                    yield _preview_event(session_id, parsed.get("problem_schema"))
                            elif parsed.get("status") in (
                                "validation_error",
                                "column_error",
                                "schema_error",
                                "tool_error",
                            ):
                                log_event(
                                    "tool_set_input_failed",
                                    session_id=session_id,
                                    status=parsed.get("status"),
                                    message=str(parsed.get("message", ""))[:300],
                                    errors=str(parsed.get("errors", []))[:300],
                                )
                        elif tool_name == "solve":
                            parsed = parse_tool_json(output)
                            if parsed and "run_id" in parsed:
                                duration_ms = 0
                                if solve_start is not None:
                                    duration_ms = int((time.perf_counter() - solve_start) * 1000)
                                widget_payload: dict[str, Any] = {}
                                with get_connection() as conn:
                                    repo = SolutionRepository(conn)
                                    run = repo.get_run(session_id, parsed["run_id"])
                                    if run is not None:
                                        widget_payload = run.widget_payload
                                yield {
                                    "event": "widget",
                                    "data": {
                                        "run_id": parsed["run_id"],
                                        "widget_payload": widget_payload,
                                        "duration_ms": duration_ms,
                                    },
                                }
                            solve_start = None

                    elif kind == "on_tool_error":
                        tool_name = event.get("name", "")
                        err = event.get("data", {}).get("error", "")
                        log_event(
                            "mcp_tool_error",
                            session_id=session_id,
                            tool_name=tool_name,
                            error=str(err)[:500],
                        )

                cont, nudge = should_continue_agent_round(
                    session_id,
                    tools_called,
                    set_input_succeeded,
                    messages,
                    round_index,
                    max_agent_rounds,
                )
                if not cont:
                    break

                log_event(
                    "chat_agent_continue",
                    session_id=session_id,
                    round_index=round_index + 1,
                    tools_called=tools_called,
                    set_input_succeeded=set_input_succeeded,
                )
                if round_text.strip():
                    lc_messages.append(AIMessage(content=round_text))
                lc_messages.append(HumanMessage(content=nudge))
                session_context = build_session_context(session_id)
                lc_messages[0] = SystemMessage(content=f"{SYSTEM_PROMPT}\n\n{session_context}")

            if not set_input_succeeded:
                state = get_session_input_state(session_id)
                if state.get("input_complete") and state.get("problem_schema_id"):
                    set_input_succeeded = True

            if set_input_succeeded and not preview_emitted:
                state = get_session_input_state(session_id)
                schema_id = state.get("problem_schema_id")
                if schema_id:
                    preview_emitted = True
                    log_event(
                        "chat_preview_sse",
                        session_id=session_id,
                        problem_schema_id=schema_id,
                        source="stream_end",
                    )
                    yield _preview_event(session_id, schema_id)

            if not full_text.strip():
                fallback = _build_empty_response_fallback(tools_called, set_input_succeeded)
                log_event(
                    "chat_empty_response",
                    session_id=session_id,
                    tools_called=tools_called,
                    fallback_preview=fallback[:200],
                )
                full_text = fallback
                yield {"event": "token", "data": {"content": fallback}}

            duration_ms = int((time.perf_counter() - start) * 1000)
            log_event(
                "chat_timing",
                session_id=session_id,
                duration_ms=duration_ms,
                llm_calls=llm_calls,
                response_chars=len(full_text),
                response_empty=not bool(full_text.strip()),
            )
            yield {
                "event": "usage",
                "data": {
                    "prompt_tokens_peak": len(full_text) // 4,
                    "output_tokens": len(full_text) // 4,
                    "context_limit": 8192,
                    "llm_calls": max(llm_calls, 1),
                },
            }
            yield {
                "event": "done",
                "data": {
                    "duration_ms": duration_ms,
                    "model": model or os.getenv("LLM_DEFAULT_MODEL", ""),
                    "llm_provider": llm_provider or os.getenv("LLM_PROVIDER", ""),
                },
            }
        except Exception as exc:
            log_event("chat_error", session_id=session_id, error=str(exc), error_type=type(exc).__name__)
            yield {"event": "error", "data": {"message": str(exc)}}


def _preview_event(session_id: str, problem_schema_id: str | None) -> dict[str, Any]:
    return {
        "event": "preview",
        "data": {
            "session_id": session_id,
            "problem_schema_id": problem_schema_id,
        },
    }


def _build_empty_response_fallback(tools_called: list[str], set_input_succeeded: bool) -> str:
    if set_input_succeeded:
        return (
            "入力データを登録しました。"
            "課題プレビューで内容を確認し、問題なければ求解ボタンを押してください。"
        )
    if "set_input" in tools_called:
        return (
            "set_input は呼ばれましたが、登録に成功しませんでした。"
            "車両データ（vehicles）が不足している、またはテーブル形式が不正な可能性があります。"
            "地点・車両の両方を含めて再送するか、サーバーログの tool_set_input_failed を確認してください。"
        )
    if "get_input_schema" in tools_called and "set_input" not in tools_called:
        return (
            "入力スキーマの確認まで完了しましたが、データ登録（set_input）が実行されませんでした。"
            "モデルが「お待ちください」だけで終了した可能性があります。"
            "同じデータを再送するか、別モデルをお試しください。"
        )
    if tools_called:
        names = ", ".join(tools_called)
        return (
            f"ツール（{names}）は実行されましたが、LLM から説明文が返りませんでした。"
            "Ollama モデルによっては応答が空になることがあります。同じ内容を再送するか、"
            "別モデルをお試しください。"
        )
    return (
        "LLM から応答がありませんでした。"
        "モデルの応答が空の可能性があります。メッセージを再送するか、別モデルをお試しください。"
    )
