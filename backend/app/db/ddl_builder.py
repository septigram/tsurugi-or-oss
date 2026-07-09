"""SQL type mapping for session input tables."""

from __future__ import annotations

TYPE_MAP = {
    "int": "INTEGER",
    "integer": "INTEGER",
    "string": "VARCHAR(256)",
    "float": "DOUBLE PRECISION",
    "double": "DOUBLE PRECISION",
}


def sql_type(column_type: str) -> str:
    return TYPE_MAP.get(column_type.lower(), "VARCHAR(256)")
