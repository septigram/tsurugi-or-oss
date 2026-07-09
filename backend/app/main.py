"""FastAPI application entry point."""

from __future__ import annotations

import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.ai import router as ai_router
from app.api.memos import router as memos_router
from app.api.problem_schemas import router as problem_schemas_router
from app.api.sessions import router as sessions_router
from app.api.solve import router as solve_router
from app.config import settings

app = FastAPI(title="tsurugi-or", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins or ["http://localhost:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_request_metadata(request: Request, call_next):
    request_id = str(uuid.uuid4())
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = int((time.perf_counter() - start) * 1000)
    response.headers["X-Request-Id"] = request_id
    response.headers["X-Response-Time-Ms"] = str(elapsed_ms)
    return response


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"error": "internal_error", "message": str(exc), "detail": {}},
    )


@app.get("/api/health")
def health():
    return {"status": "ok"}


app.include_router(problem_schemas_router, prefix="/api")
app.include_router(sessions_router, prefix="/api")
app.include_router(solve_router, prefix="/api")
app.include_router(memos_router, prefix="/api")
app.include_router(ai_router, prefix="/api")
