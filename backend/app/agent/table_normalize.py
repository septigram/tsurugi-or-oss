"""Normalize LLM-produced set_input tables payloads."""

from __future__ import annotations

import json
from typing import Any

from app.schema_registry.registry import ProblemSchema


def _column_names(schema: ProblemSchema, logical_name: str) -> list[str]:
    for table in schema.input_tables:
        if table.logical_name == logical_name:
            return [col.name for col in table.columns]
    return []


def _row_to_dict(row: Any, column_names: list[str]) -> dict[str, Any]:
    if isinstance(row, dict):
        return dict(row)
    if isinstance(row, list) and column_names:
        width = min(len(column_names), len(row))
        return dict(zip(column_names[:width], row[:width]))
    return {}


def _extract_rows(table_data: Any, column_names: list[str]) -> list[dict[str, Any]]:
    if table_data is None:
        return []
    if isinstance(table_data, list):
        return [_row_to_dict(row, column_names) for row in table_data]
    if isinstance(table_data, dict):
        if "rows" in table_data:
            inner = table_data["rows"]
            if isinstance(inner, list):
                return [_row_to_dict(row, column_names) for row in inner]
        if column_names and any(key in column_names for key in table_data.keys()):
            return [_row_to_dict(table_data, column_names)]
    return []


def normalize_tables_payload(
    tables: Any,
    schema: ProblemSchema,
) -> dict[str, list[dict[str, Any]]]:
    if isinstance(tables, str):
        tables = json.loads(tables)
    if not isinstance(tables, dict):
        return {}

    normalized: dict[str, list[dict[str, Any]]] = {}
    for logical_name, table_data in tables.items():
        column_names = _column_names(schema, logical_name)
        normalized[logical_name] = _extract_rows(table_data, column_names)
    return normalized
