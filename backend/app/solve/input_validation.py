"""Shared input validation for solve pipeline and set_input tool."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.db.input_repository import SessionInputRepository
from app.schema_registry.registry import ColumnDef, InputTableDef, ProblemSchema


@dataclass
class ValidationError:
    code: str
    table: str
    column: str = ""
    message: str = ""

    def to_dict(self) -> dict[str, str]:
        result: dict[str, str] = {"code": self.code, "table": self.table, "message": self.message}
        if self.column:
            result["column"] = self.column
        return result


def _coerce_value(value: Any, col: ColumnDef) -> tuple[Any, ValidationError | None]:
    if value is None or value == "":
        return None, None
    col_type = col.type.lower()
    try:
        if col_type in ("int", "integer"):
            return int(value), None
        if col_type in ("float", "double"):
            return float(value), None
        return str(value), None
    except (TypeError, ValueError):
        return None, ValidationError(
            code="type_error",
            table="",
            column=col.name,
            message=f"列 {col.name} の型が {col.type} と一致しません: {value!r}",
        )


def validate_row_columns(
    row: dict[str, Any],
    table_def: InputTableDef,
) -> tuple[dict[str, Any], list[ValidationError]]:
    """Validate and coerce a single row against table column definitions."""
    errors: list[ValidationError] = []
    known_cols = {c.name for c in table_def.columns}
    coerced: dict[str, Any] = {}

    for key in row:
        if key not in known_cols:
            errors.append(
                ValidationError(
                    code="unknown_column",
                    table=table_def.logical_name,
                    column=key,
                    message=f"未定義の列: {key}",
                )
            )

    for col in table_def.columns:
        raw = row.get(col.name)
        if raw is None or raw == "":
            if col.required:
                errors.append(
                    ValidationError(
                        code="missing_required_column",
                        table=table_def.logical_name,
                        column=col.name,
                        message=f"必須列 {col.name} が未設定です",
                    )
                )
            continue
        value, type_err = _coerce_value(raw, col)
        if type_err is not None:
            type_err.table = table_def.logical_name
            errors.append(type_err)
        else:
            coerced[col.name] = value

    return coerced, errors


def validate_packing_container_3d(
    input_data: dict[str, list[dict[str, Any]]],
) -> list[ValidationError]:
    """Domain validation for packing.container_3d (RFC-004 §5.5)."""
    errors: list[ValidationError] = []
    containers = input_data.get("container", [])
    box_types = input_data.get("box_types", [])

    if len(containers) != 1:
        errors.append(
            ValidationError(
                code="validation_error",
                table="container",
                message="container テーブルはちょうど 1 行必要です",
            )
        )
        return errors

    if not box_types:
        errors.append(
            ValidationError(
                code="validation_error",
                table="box_types",
                message="box_types テーブルに行が必要です",
            )
        )
        return errors

    c = containers[0]
    try:
        cw = int(c["width"])
        ch = int(c["height"])
        cd = int(c["depth"])
    except (KeyError, TypeError, ValueError):
        errors.append(
            ValidationError(
                code="validation_error",
                table="container",
                message="container の寸法が不正です",
            )
        )
        return errors

    if cw <= 0 or ch <= 0 or cd <= 0:
        errors.append(
            ValidationError(
                code="validation_error",
                table="container",
                message="container の寸法は正の整数である必要があります",
            )
        )

    for row in box_types:
        try:
            bw = int(row["width"])
            bh = int(row["height"])
            bd = int(row["depth"])
            qty = int(row["quantity"])
            type_id = int(row["type_id"])
        except (KeyError, TypeError, ValueError):
            errors.append(
                ValidationError(
                    code="validation_error",
                    table="box_types",
                    message=f"箱種 type_id={row.get('type_id')} のデータが不正です",
                )
            )
            continue

        if qty <= 0:
            errors.append(
                ValidationError(
                    code="validation_error",
                    table="box_types",
                    column="quantity",
                    message=f"箱種 {type_id} の quantity は正である必要があります",
                )
            )
        if bw <= 0 or bh <= 0 or bd <= 0:
            errors.append(
                ValidationError(
                    code="validation_error",
                    table="box_types",
                    message=f"箱種 {type_id} の寸法は正の整数である必要があります",
                )
            )
            continue

        fits_0 = bd <= cd and bw <= cw and bh <= ch
        fits_90 = bw <= cd and bd <= cw and bh <= ch
        if not fits_0 and not fits_90:
            errors.append(
                ValidationError(
                    code="validation_error",
                    table="box_types",
                    message=f"箱種 {type_id} は回転後もコンテナに収まりません",
                )
            )

    return errors


def validate_session_input(
    session_id: str,
    schema: ProblemSchema,
    input_repo: SessionInputRepository,
) -> tuple[dict[str, list[dict[str, Any]]], list[ValidationError]]:
    """Read session input and validate required tables have rows."""
    input_data = input_repo.read_all_input(session_id, schema)
    errors: list[ValidationError] = []
    for table in schema.input_tables:
        if table.required and not input_data.get(table.logical_name):
            errors.append(
                ValidationError(
                    code="missing_required_table",
                    table=table.logical_name,
                    message=f"必須テーブル {table.logical_name} に行がありません",
                )
            )
    if not errors and schema.problem_schema_id == "packing.container_3d":
        errors.extend(validate_packing_container_3d(input_data))
    return input_data, errors


def input_summary(
    schema: ProblemSchema,
    input_data: dict[str, list[dict[str, Any]]],
) -> dict[str, int]:
    return {
        table.logical_name: len(input_data.get(table.logical_name, []))
        for table in schema.input_tables
    }
