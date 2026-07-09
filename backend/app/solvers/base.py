"""Solver adapter protocol."""

from __future__ import annotations

from typing import Any, Protocol

from app.models.solve import SolveParams, SolveResult


class SolverAdapter(Protocol):
    def solve(
        self,
        input_data: dict[str, list[dict[str, Any]]],
        params: SolveParams,
    ) -> SolveResult: ...
