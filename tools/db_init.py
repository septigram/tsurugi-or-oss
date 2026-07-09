"""Apply DDL scripts to Tsurugi."""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "backend"))

from app.db.connection import get_connection


def apply_ddl(ddl_dir: Path | None = None) -> None:
    ddl_path = ddl_dir or _REPO_ROOT / "db" / "ddl"
    with get_connection() as conn:
        for sql_file in sorted(ddl_path.glob("*.sql")):
            sql = sql_file.read_text(encoding="utf-8")
            statements = [s.strip() for s in sql.split(";") if s.strip()]
            with conn.cursor() as cur:
                for stmt in statements:
                    cur.execute(stmt)
            conn.commit()
            print(f"Applied: {sql_file.name}")


def apply_dml(dml_dir: Path | None = None) -> None:
    dml_path = dml_dir or _REPO_ROOT / "db" / "dml"
    if not dml_path.exists():
        return
    with get_connection() as conn:
        for sql_file in sorted(dml_path.glob("*.sql")):
            sql = sql_file.read_text(encoding="utf-8")
            statements = [
                s.strip()
                for s in sql.split(";")
                if s.strip() and not s.strip().startswith("--")
            ]
            if not statements:
                continue
            with conn.cursor() as cur:
                for stmt in statements:
                    cur.execute(stmt)
            conn.commit()
            print(f"Applied: {sql_file.name}")


def init_all() -> None:
    apply_ddl()
    apply_dml()
    sys.path.insert(0, str(_REPO_ROOT / "tools"))
    from seed_demo import seed_demo_data

    seed_demo_data(force=True)


if __name__ == "__main__":
    init_all()
