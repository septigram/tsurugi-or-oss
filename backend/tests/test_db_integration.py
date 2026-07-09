"""Integration tests requiring Tsurugi."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_REPO_ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "tools"))

from app.db import OptimisticLockError, SessionInputRepository, SessionRepository, get_connection
from app.models.solve import SolveParams
from app.schema_registry import get_registry
from app.solve.pipeline import SolvePipeline
from generate_sample import generate_job_shop, generate_vrp
from db_init import apply_ddl

pytestmark = pytest.mark.integration


def _tsurugi_available() -> bool:
    try:
        with get_connection() as conn:
            conn.list_tables()
        return True
    except Exception:
        return False


@pytest.fixture(scope="module")
def ensure_db():
    if not _tsurugi_available():
        pytest.skip("Tsurugi not available")
    apply_ddl()


def test_session_crud(ensure_db):
    registry = get_registry()
    schema = registry.require("scheduling.interval_job_shop")
    with get_connection() as conn:
        repo = SessionRepository(conn)
        session = repo.create_session("test-session", schema.problem_schema_id, schema)
        session_id = session["session_id"]
        fetched = repo.get_session(session_id)
        assert fetched is not None
        assert fetched["title"] == "test-session"
        repo.delete_session(session_id, schema)
        assert repo.get_session(session_id) is None


def test_input_crud_and_optimistic_lock(ensure_db):
    registry = get_registry()
    schema = registry.require("scheduling.interval_job_shop")
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        session = session_repo.create_session("test-input", schema.problem_schema_id, schema)
        session_id = session["session_id"]
        input_repo = SessionInputRepository(conn)
        row = input_repo.insert_row(
            session_id,
            "tasks",
            schema,
            {"task_id": 1, "name": "t1", "priority": 1},
        )
        rows = input_repo.list_rows(session_id, "tasks", schema)
        assert len(rows) == 1
        updated = input_repo.update_row(
            session_id, "tasks", schema, row["row_id"], {"name": "t1-upd"}, row["row_version"]
        )
        assert updated["row_version"] == 2
        with pytest.raises(OptimisticLockError):
            input_repo.update_row(
                session_id, "tasks", schema, row["row_id"], {"name": "x"}, row["row_version"]
            )
        session_repo.delete_session(session_id, schema)


def test_delete_input_row(ensure_db):
    registry = get_registry()
    schema = registry.require("scheduling.interval_job_shop")
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        session = session_repo.create_session("test-delete-row", schema.problem_schema_id, schema)
        session_id = session["session_id"]
        input_repo = SessionInputRepository(conn)
        row1 = input_repo.insert_row(
            session_id,
            "tasks",
            schema,
            {"task_id": 1, "name": "keep", "priority": 1},
        )
        row2 = input_repo.insert_row(
            session_id,
            "tasks",
            schema,
            {"task_id": 2, "name": "remove", "priority": 2},
        )
        assert input_repo.delete_row(session_id, "tasks", schema, row2["row_id"]) is True
        rows = input_repo.list_rows(session_id, "tasks", schema)
        assert len(rows) == 1
        assert rows[0]["row_id"] == row1["row_id"]
        assert input_repo.delete_row(session_id, "tasks", schema, 9999) is False
        session_repo.delete_session(session_id, schema)


def test_insert_csv_replaces_existing_rows(ensure_db):
    registry = get_registry()
    schema = registry.require("scheduling.interval_job_shop")
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        session = session_repo.create_session("test-csv", schema.problem_schema_id, schema)
        session_id = session["session_id"]
        input_repo = SessionInputRepository(conn)
        input_repo.insert_row(
            session_id,
            "tasks",
            schema,
            {"task_id": 1, "name": "old-task", "priority": 1},
        )
        csv_content = "task_id,name,priority\n2,new-task,5\n"
        result = input_repo.insert_csv(session_id, "tasks", schema, csv_content)
        assert result["inserted"] == 1
        assert result["errors"] == []
        rows = input_repo.list_rows(session_id, "tasks", schema)
        assert len(rows) == 1
        assert rows[0]["task_id"] == 2
        assert rows[0]["name"] == "new-task"
        session_repo.delete_session(session_id, schema)


def test_solve_api_path_job_shop(ensure_db):
    registry = get_registry()
    schema = registry.require("scheduling.interval_job_shop")
    data = generate_job_shop(num_tasks=5, num_resources=3, seed=1)
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        session = session_repo.create_session("test-solve", schema.problem_schema_id, schema)
        session_id = session["session_id"]
        input_repo = SessionInputRepository(conn)
        for task in data["tasks"]:
            input_repo.insert_row(session_id, "tasks", schema, task)
        for op in data["operations"]:
            input_repo.insert_row(session_id, "operations", schema, op)
        pipeline = SolvePipeline(conn)
        response = pipeline.solve(session_id, schema.problem_schema_id, None, SolveParams(max_time_seconds=30))
        assert response.status in ("OPTIMAL", "FEASIBLE")
        assert response.solution_type == "timeline"
        assert len(response.rows) > 0
        assert response.widget_payload["solution_type"] == "timeline"
        session_repo.delete_session(session_id, schema)


def test_solve_api_path_vrp(ensure_db):
    registry = get_registry()
    schema = registry.require("routing.basic_vrp")
    data = generate_vrp(num_nodes=10, num_vehicles=2, seed=2)
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        session = session_repo.create_session("test-vrp", schema.problem_schema_id, schema)
        session_id = session["session_id"]
        input_repo = SessionInputRepository(conn)
        for node in data["nodes"]:
            input_repo.insert_row(session_id, "nodes", schema, node)
        for vehicle in data["vehicles"]:
            input_repo.insert_row(session_id, "vehicles", schema, vehicle)
        pipeline = SolvePipeline(conn)
        response = pipeline.solve(session_id, schema.problem_schema_id, None, SolveParams(max_time_seconds=30))
        assert response.status in ("OPTIMAL", "FEASIBLE")
        assert response.solution_type == "route_2d"
        session_repo.delete_session(session_id, schema)
