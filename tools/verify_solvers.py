#!/usr/bin/env python3
"""Verify all preset solvers via APPLY VerifySolvers UDTF."""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "backend"))

from app.db.connection import get_connection
from app.solve.apply_sql import build_apply_verify_sql, fetch_apply_rows


def main() -> int:
    failed = False
    sql = build_apply_verify_sql(30)
    with get_connection() as conn:
        rows = fetch_apply_rows(conn, sql)

    for row in rows:
        schema_id = row.get("problem_schema", "")
        print(f"=== {schema_id} ===")
        print(f"  solver: {row.get('solver')}")
        print(f"  status: {row.get('status')}")
        print(f"  objective: {row.get('objective_value')}")
        print(f"  rows: {row.get('row_count')}")
        elapsed = row.get("elapsed_seconds")
        ok = int(row.get("ok") or 0)
        status_mark = "OK" if ok else "FAIL"
        print(f"  elapsed: {float(elapsed):.2f}s [{status_mark}]")
        if not ok:
            failed = True
        print()

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
