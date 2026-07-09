"""Pydantic API models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    error: str
    message: str
    detail: dict[str, Any] = Field(default_factory=dict)


class SolveParamsModel(BaseModel):
    max_time_seconds: int = 30


class SolveRequestModel(BaseModel):
    problem_schema: str
    solver: str | None = None
    params: SolveParamsModel | None = None


class CreateSessionRequest(BaseModel):
    title: str
    problem_schema_id: str | None = None
