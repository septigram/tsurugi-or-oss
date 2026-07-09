"""Problem schema API routes."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.schema_registry import get_registry

router = APIRouter(prefix="/problem-schemas", tags=["problem-schemas"])

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
_TEMPLATES_ROOT = _REPO_ROOT / "tools" / "templates"


def _summary(schema) -> dict:
    return {
        "problem_schema_id": schema.problem_schema_id,
        "display_name": schema.display_name,
        "description": schema.description,
        "default_solver": schema.default_solver,
        "candidate_solvers": schema.candidate_solvers,
        "solution_type": schema.solution_type,
    }


@router.get("")
def list_problem_schemas():
    registry = get_registry()
    return [_summary(s) for s in registry.list_all()]


@router.get("/{problem_schema_id}")
def get_problem_schema(problem_schema_id: str):
    registry = get_registry()
    schema = registry.get(problem_schema_id)
    if schema is None:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Schema not found"})
    detail = _summary(schema)
    detail["input_tables"] = [
        {
            "logical_name": t.logical_name,
            "display_name": t.display_name,
            "description": t.description,
            "required": t.required,
            "columns": [
                {
                    "name": c.name,
                    "type": c.type,
                    "required": c.required,
                    "label": c.label,
                    "description": c.description,
                }
                for c in t.columns
            ],
        }
        for t in schema.input_tables
    ]
    detail["output_columns"] = schema.output_columns
    return detail


@router.get("/{problem_schema_id}/templates/{logical_table}.csv")
def download_csv_template(problem_schema_id: str, logical_table: str):
    registry = get_registry()
    schema = registry.get(problem_schema_id)
    if schema is None:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Schema not found"})
    table_names = {t.logical_name for t in schema.input_tables}
    if logical_table not in table_names:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": f"Table not found: {logical_table}"},
        )
    path = _TEMPLATES_ROOT / problem_schema_id / f"{logical_table}.csv"
    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": f"Template not found: {logical_table}"},
        )
    return FileResponse(
        path,
        media_type="text/csv",
        filename=f"{logical_table}.csv",
    )
