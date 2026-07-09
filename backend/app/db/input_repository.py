"""Session input table repository."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

import tsurugi_dbapi as tsurugi

from app.db.ddl_builder import sql_type
from app.db.naming import session_table_name
from app.schema_registry.registry import ColumnDef, InputTableDef, ProblemSchema


class OptimisticLockError(Exception):
    pass


class SessionInputRepository:
    def __init__(self, conn: tsurugi.Connection) -> None:
        self._conn = conn

    def create_tables(self, session_id: str, schema: ProblemSchema) -> None:
        for table in schema.input_tables:
            self._create_table(session_id, table)

    def _create_table(self, session_id: str, table: InputTableDef) -> None:
        table_name = session_table_name(session_id, table.logical_name)
        col_defs = ["row_id INTEGER NOT NULL PRIMARY KEY"]
        for col in table.columns:
            null_sql = "" if col.required else ""
            col_defs.append(f"{col.name} {sql_type(col.type)}{null_sql}")
        col_defs.append("row_version INTEGER NOT NULL DEFAULT 1")
        ddl = f"CREATE TABLE IF NOT EXISTS {table_name} ({', '.join(col_defs)})"
        with self._conn.cursor() as cur:
            cur.execute(ddl)
        self._conn.commit()

    def list_rows(self, session_id: str, logical_table: str, schema: ProblemSchema) -> list[dict[str, Any]]:
        table_def = self._get_table_def(schema, logical_table)
        table_name = session_table_name(session_id, logical_table)
        col_names = ["row_id"] + [c.name for c in table_def.columns] + ["row_version"]
        sql = f"SELECT {', '.join(col_names)} FROM {table_name} ORDER BY row_id"
        with self._conn.cursor() as cur:
            try:
                cur.execute(sql)
                rows = cur.fetchall()
            except Exception:
                return []
        return [dict(zip(col_names, row)) for row in rows]

    def insert_row(
        self,
        session_id: str,
        logical_table: str,
        schema: ProblemSchema,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        table_def = self._get_table_def(schema, logical_table)
        self._create_table(session_id, table_def)
        table_name = session_table_name(session_id, logical_table)
        row_id = self._next_row_id(table_name)
        col_names = [c.name for c in table_def.columns]
        insert_cols = ["row_id"] + col_names + ["row_version"]
        placeholders = [f":{c}" for c in insert_cols]
        params: dict[str, Any] = {"row_id": row_id, "row_version": 1}
        for col in col_names:
            params[col] = data.get(col)
        sql = (
            f"INSERT INTO {table_name} ({', '.join(insert_cols)}) "
            f"VALUES ({', '.join(placeholders)})"
        )
        with self._conn.cursor() as cur:
            cur.execute(sql, params)
        self._conn.commit()
        return {"row_id": row_id, "row_version": 1, **{c: params[c] for c in col_names}}

    def update_row(
        self,
        session_id: str,
        logical_table: str,
        schema: ProblemSchema,
        row_id: int,
        data: dict[str, Any],
        expected_version: int,
    ) -> dict[str, Any]:
        table_def = self._get_table_def(schema, logical_table)
        table_name = session_table_name(session_id, logical_table)
        col_names = [c.name for c in table_def.columns]
        set_parts = [f"{c} = :{c}" for c in col_names if c in data]
        set_parts.append("row_version = row_version + 1")
        sql = (
            f"UPDATE {table_name} SET {', '.join(set_parts)} "
            f"WHERE row_id = :row_id AND row_version = :expected_version"
        )
        params: dict[str, Any] = {
            "row_id": row_id,
            "expected_version": expected_version,
            **{k: v for k, v in data.items() if k in col_names},
        }
        with self._conn.cursor() as cur:
            cur.execute(sql, params)
            if cur.rowcount == 0:
                raise OptimisticLockError(f"row_version conflict for row_id={row_id}")
        self._conn.commit()
        new_version = expected_version + 1
        return {"row_id": row_id, "row_version": new_version, **params}

    def delete_row(
        self,
        session_id: str,
        logical_table: str,
        schema: ProblemSchema,
        row_id: int,
    ) -> bool:
        self._get_table_def(schema, logical_table)
        table_name = session_table_name(session_id, logical_table)
        with self._conn.cursor() as cur:
            try:
                cur.execute(
                    f"DELETE FROM {table_name} WHERE row_id = :row_id",
                    {"row_id": row_id},
                )
                deleted = cur.rowcount > 0
            except Exception:
                return False
        self._conn.commit()
        return deleted

    def delete_all_rows(
        self, session_id: str, logical_table: str, schema: ProblemSchema
    ) -> None:
        table_name = session_table_name(session_id, logical_table)
        with self._conn.cursor() as cur:
            try:
                cur.execute(f"DELETE FROM {table_name}")
            except Exception:
                pass
        self._conn.commit()

    def read_all_input(
        self, session_id: str, schema: ProblemSchema
    ) -> dict[str, list[dict[str, Any]]]:
        result: dict[str, list[dict[str, Any]]] = {}
        for table in schema.input_tables:
            rows = self.list_rows(session_id, table.logical_name, schema)
            business_rows = []
            for row in rows:
                business = {k: v for k, v in row.items() if k not in ("row_id", "row_version")}
                business_rows.append(business)
            if business_rows or table.required:
                result[table.logical_name] = business_rows
        return result

    def insert_csv(
        self,
        session_id: str,
        logical_table: str,
        schema: ProblemSchema,
        csv_content: str,
    ) -> dict[str, Any]:
        table_def = self._get_table_def(schema, logical_table)
        self.delete_all_rows(session_id, logical_table, schema)
        reader = csv.DictReader(io.StringIO(csv_content))
        inserted = 0
        errors: list[str] = []
        for i, row in enumerate(reader):
            try:
                data = {}
                for col in table_def.columns:
                    val = row.get(col.name)
                    if val is not None and val != "":
                        if col.type in ("int", "integer"):
                            data[col.name] = int(val)
                        elif col.type in ("float", "double"):
                            data[col.name] = float(val)
                        else:
                            data[col.name] = val
                self.insert_row(session_id, logical_table, schema, data)
                inserted += 1
            except Exception as exc:
                errors.append(f"row {i + 1}: {exc}")
        return {"inserted": inserted, "errors": errors}

    def _next_row_id(self, table_name: str) -> int:
        sql = f"SELECT COALESCE(MAX(row_id), 0) + 1 FROM {table_name}"
        with self._conn.cursor() as cur:
            try:
                cur.execute(sql)
                row = cur.fetchone()
                return int(row[0]) if row else 1
            except Exception:
                return 1

    @staticmethod
    def _get_table_def(schema: ProblemSchema, logical_table: str) -> InputTableDef:
        for table in schema.input_tables:
            if table.logical_name == logical_table:
                return table
        raise KeyError(f"Unknown logical table: {logical_table}")
