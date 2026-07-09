"""Problem schema registry."""

from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from app.solvers.base import SolverAdapter

PRESETS_DIR = Path(__file__).parent / "presets"


@dataclass
class ColumnDef:
    name: str
    type: str
    required: bool = True
    label: str = ""
    description: str = ""


@dataclass
class InputTableDef:
    logical_name: str
    required: bool
    columns: list[ColumnDef] = field(default_factory=list)
    display_name: str = ""
    description: str = ""


@dataclass
class ProblemSchema:
    problem_schema_id: str
    display_name: str
    description: str
    default_solver: str
    candidate_solvers: list[str]
    solution_type: str
    adapter: str
    input_tables: list[InputTableDef]
    output_columns: list[str]

    def resolve_solver(self, solver: str | None) -> str:
        if solver is None or solver == "":
            return self.default_solver
        if solver not in self.candidate_solvers:
            raise ValueError(
                f"Solver '{solver}' is not in candidate_solvers for {self.problem_schema_id}"
            )
        return solver

    def load_adapter(self) -> SolverAdapter:
        module_path, class_name = self.adapter.rsplit(":", 1)
        module = importlib.import_module(module_path)
        adapter_cls = getattr(module, class_name)
        return adapter_cls()


def _parse_schema(data: dict[str, Any]) -> ProblemSchema:
    input_tables = []
    for table in data["input_tables"]:
        columns = [
            ColumnDef(
                name=col["name"],
                type=col["type"],
                required=col.get("required", True),
                label=col.get("label", col["name"]),
                description=col.get("description", ""),
            )
            for col in table["columns"]
        ]
        input_tables.append(
            InputTableDef(
                logical_name=table["logical_name"],
                required=table.get("required", True),
                columns=columns,
                display_name=table.get("display_name", table["logical_name"]),
                description=table.get("description", ""),
            )
        )
    return ProblemSchema(
        problem_schema_id=data["problem_schema_id"],
        display_name=data["display_name"],
        description=data["description"],
        default_solver=data["default_solver"],
        candidate_solvers=list(data["candidate_solvers"]),
        solution_type=data["solution_type"],
        adapter=data["adapter"],
        input_tables=input_tables,
        output_columns=list(data["output_columns"]),
    )


class SchemaRegistry:
    def __init__(self, presets_dir: Path | None = None) -> None:
        self._presets_dir = presets_dir or PRESETS_DIR
        self._schemas: dict[str, ProblemSchema] = {}
        self._load_all()

    def _load_all(self) -> None:
        for path in sorted(self._presets_dir.glob("*.yaml")):
            with path.open(encoding="utf-8") as f:
                data = yaml.safe_load(f)
            schema = _parse_schema(data)
            self._schemas[schema.problem_schema_id] = schema

    def list_all(self) -> list[ProblemSchema]:
        return list(self._schemas.values())

    def get(self, problem_schema_id: str) -> ProblemSchema | None:
        return self._schemas.get(problem_schema_id)

    def require(self, problem_schema_id: str) -> ProblemSchema:
        schema = self.get(problem_schema_id)
        if schema is None:
            raise KeyError(f"Unknown problem_schema_id: {problem_schema_id}")
        return schema


_default_registry: SchemaRegistry | None = None


def get_registry() -> SchemaRegistry:
    global _default_registry
    if _default_registry is None:
        _default_registry = SchemaRegistry()
    return _default_registry
