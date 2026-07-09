"""AI models and chat API routes."""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.agent import AgentService, AiModelService
from app.agent.chat_persistence import (
    ChatStreamCollector,
    save_assistant_message,
    save_preview_message,
    save_user_message_if_new,
)
from app.db import ChatMessageRepository, SessionRepository, get_connection
from app.log_buffer import get_recent, log_event

router = APIRouter(tags=["ai"])


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    llm_provider: str | None = None
    model: str | None = None


class ChatMessageResponse(BaseModel):
    message_id: str
    role: str
    content: str
    created_at: str
    metadata_json: dict | None = None


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageResponse])
def list_session_messages(session_id: str):
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        if session_repo.get_session(session_id) is None:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Session not found"})
        repo = ChatMessageRepository(conn)
        return repo.list_by_session(session_id)


@router.get("/ai/models")
def list_ai_models():
    service = AiModelService()
    return service.list_models()


@router.post("/sessions/{session_id}/chat")
async def chat_session(session_id: str, body: ChatRequest):
    model_service = AiModelService()
    agent = AgentService()
    log_event(
        "chat_api",
        phase="request",
        session_id=session_id,
        message_count=len(body.messages),
        llm_provider=body.llm_provider,
        model=body.model,
    )
    if not model_service.is_llm_configured():
        log_event("chat_api", phase="rejected", session_id=session_id, reason="llm_unavailable")
        raise HTTPException(
            status_code=503,
            detail={"error": "llm_unavailable", "message": "LLM is not configured"},
        )
    try:
        llm_provider, model = model_service.validate_selection(body.llm_provider, body.model)
    except ValueError as exc:
        log_event(
            "chat_api",
            phase="rejected",
            session_id=session_id,
            reason="invalid_model",
            error=str(exc),
        )
        raise HTTPException(
            status_code=503,
            detail={"error": "llm_unavailable", "message": str(exc)},
        ) from exc
    with get_connection() as conn:
        if SessionRepository(conn).get_session(session_id) is None:
            log_event("chat_api", phase="rejected", session_id=session_id, reason="session_not_found")
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Session not found"})

    messages = [m.model_dump() for m in body.messages if m.content]
    save_user_message_if_new(session_id, messages)

    async def event_stream():
        log_event(
            "chat_api",
            phase="stream_start",
            session_id=session_id,
            llm_provider=llm_provider,
            model=model,
        )
        collector = ChatStreamCollector()
        try:
            async for event in agent.stream_chat(
                session_id,
                messages,
                llm_provider,
                model,
            ):
                collector.on_event(event["event"], event["data"])
                if event["event"] == "preview":
                    schema_id = event["data"].get("problem_schema_id")
                    if isinstance(schema_id, str) and schema_id:
                        save_preview_message(session_id, schema_id)
                yield f"event: {event['event']}\ndata: {json.dumps(event['data'], ensure_ascii=False)}\n\n"
            save_assistant_message(
                session_id,
                collector.assistant_content,
                collector.build_metadata(),
            )
            log_event("chat_api", phase="stream_end", session_id=session_id)
        except Exception as exc:
            if collector.assistant_content.strip() or collector.build_metadata():
                save_assistant_message(
                    session_id,
                    collector.assistant_content,
                    collector.build_metadata(),
                )
            log_event("chat_api", phase="stream_error", session_id=session_id, error=str(exc))
            raise

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/logs/recent")
def recent_logs(after: int = 0):
    return get_recent(after)
