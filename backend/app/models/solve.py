"""Solve pipeline data types."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SolveParams:
    max_time_seconds: int = 30


@dataclass
class SolveResult:
    status: str
    objective_value: float | None
    solution_type: str
    rows: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class SolveResponse:
    run_id: str
    status: str
    objective_value: float | None
    solution_type: str
    problem_schema: str
    solver: str
    rows: list[dict[str, Any]] = field(default_factory=list)
    widget_payload: dict[str, Any] = field(default_factory=dict)
