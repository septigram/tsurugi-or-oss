"""Acceptance tests for success criteria SC-1 through SC-6."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import grpc
import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_REPO_ROOT / "backend"))
sys.path.insert(0, str(_REPO_ROOT / "tools"))
sys.path.insert(0, str(_REPO_ROOT))

from app.db import MemoRepository, SessionInputRepository, SessionRepository, get_connection
from app.models.solve import SolveParams
from app.schema_registry import get_registry
from app.solve.pipeline import SolvePipeline
from db_init import init_all
from udtf.server import solve_pb2, solve_pb2_grpc

pytestmark = pytest.mark.integration

API_BASE = "http://localhost:8000/api"
UDTF_HOST = "localhost:50051"


def _tsurugi_available() -> bool:
    try:
        with get_connection() as conn:
            conn.list_tables()
        return True
    except Exception:
        return False


def _api_available() -> bool:
    try:
        r = httpx.get(f"{API_BASE}/health", timeout=3.0)
        return r.status_code == 200
    except Exception:
        return False


def _udtf_available() -> bool:
    try:
        channel = grpc.insecure_channel(UDTF_HOST)
        grpc.channel_ready_future(channel).result(timeout=3)
        channel.close()
        return True
    except Exception:
        return False


@pytest.fixture(scope="module")
def ensure_data():
    if not _tsurugi_available():
        pytest.skip("Tsurugi not available")
    init_all()


class TestSC1SchedulingTimeline:
    """SC-1: scheduling.interval_job_shop → timeline widget payload."""

    def test_demo_sched_solve_timeline(self, ensure_data):
        with get_connection() as conn:
            pipeline = SolvePipeline(conn)
            result = pipeline.solve(
                "demo-sched-001",
                "scheduling.interval_job_shop",
                None,
                SolveParams(max_time_seconds=30),
            )
        assert result.status in ("OPTIMAL", "FEASIBLE")
        assert result.solution_type == "timeline"
        assert len(result.rows) > 0
        wp = result.widget_payload
        assert wp["solution_type"] == "timeline"
        assert len(wp.get("intervals", [])) > 0

    def test_sc1_via_api(self, ensure_data):
        client = TestClient(app)
        r = client.post(
            "/api/sessions/demo-sched-001/solve",
            json={"problem_schema": "scheduling.interval_job_shop"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["solution_type"] == "timeline"
        assert data["widget_payload"]["intervals"]


class TestSC2VrpRoute2d:
    """SC-2: routing.basic_vrp → route_2d."""

    def test_demo_vrp_solve_route_2d(self, ensure_data):
        with get_connection() as conn:
            pipeline = SolvePipeline(conn)
            result = pipeline.solve(
                "demo-vrp-001",
                "routing.basic_vrp",
                None,
                SolveParams(max_time_seconds=30),
            )
        assert result.status in ("OPTIMAL", "FEASIBLE")
        assert result.solution_type == "route_2d"
        wp = result.widget_payload
        assert wp["solution_type"] == "route_2d"
        assert len(wp.get("routes", [])) > 0
        assert len(wp.get("nodes", [])) > 0


class TestSC3Reschedule:
    """SC-3: fixed intervals respected in reschedule."""

    def test_demo_sched_002_reschedule(self, ensure_data):
        with get_connection() as conn:
            pipeline = SolvePipeline(conn)
            input_repo = SessionInputRepository(conn)
            schema = get_registry().require("scheduling.interval_job_shop_reschedule")
            result = pipeline.solve(
                "demo-sched-002",
                "scheduling.interval_job_shop_reschedule",
                None,
                SolveParams(max_time_seconds=30),
            )
            fixed = input_repo.read_all_input("demo-sched-002", schema).get("fixed_assignments", [])
        assert result.status in ("OPTIMAL", "FEASIBLE")
        for fa in fixed:
            row = next(
                r for r in result.rows
                if r["task_id"] == fa["task_id"] and r["sequence"] == fa["sequence"]
            )
            assert row["start_time"] == fa["start_time"]
            assert row["end_time"] == fa["end_time"]


class TestApplySolvePath:
    """INT-UDTF-02: backend APPLY path and tsurugi_sql logging."""

    def test_pipeline_logs_apply_sql(self, ensure_data):
        from app.log_buffer import get_recent

        cursor_before = get_recent(0)["next_cursor"]
        with get_connection() as conn:
            pipeline = SolvePipeline(conn)
            pipeline.solve("demo-sched-001", "scheduling.interval_job_shop", None, SolveParams())
        logs = get_recent(cursor_before)["items"]
        sql_events = [item for item in logs if item.get("event") == "tsurugi_sql"]
        assert sql_events
        assert "APPLY Solve" in str(sql_events[-1].get("sql", ""))
        assert "CAST(30 AS INT)" in str(sql_events[-1].get("sql", ""))
        assert "p.max_time_seconds" in str(sql_events[-1].get("sql", ""))

    def test_api_matches_pipeline_objective(self, ensure_data):
        with get_connection() as conn:
            pipeline = SolvePipeline(conn)
            pip_result = pipeline.solve(
                "demo-sched-001",
                "scheduling.interval_job_shop",
                None,
                SolveParams(max_time_seconds=30),
            )
        client = TestClient(app)
        api_result = client.post(
            "/api/sessions/demo-sched-001/solve",
            json={"problem_schema": "scheduling.interval_job_shop"},
        )
        assert api_result.status_code == 200
        body = api_result.json()
        assert body["status"] in ("OPTIMAL", "FEASIBLE")
        assert pip_result.objective_value is not None
        assert body["objective_value"] is not None
        assert abs(pip_result.objective_value - body["objective_value"]) < 0.01


class TestSC4UdtfGrpc:
    """SC-4: UDTF Solve gRPC streaming (same pipeline as tgsql APPLY)."""

    def test_udtf_grpc_job_shop(self, ensure_data):
        if not _udtf_available():
            pytest.skip("UDTF server not running on :50051")
        channel = grpc.insecure_channel(UDTF_HOST)
        stub = solve_pb2_grpc.SolveServiceStub(channel)
        responses = list(
            stub.Solve(
                solve_pb2.SolveRequest(
                    session_id="demo-sched-001",
                    problem_schema="scheduling.interval_job_shop",
                    solver="cp_sat",
                    max_time_seconds=30,
                )
            )
        )
        channel.close()
        assert len(responses) > 0
        assert responses[0].status in ("OPTIMAL", "FEASIBLE")
        assert responses[0].task_id >= 0 or responses[0].row_index >= 0


class TestSC5MemoHandoff:
    """SC-5: save_memo / get_memo across sessions."""

    def test_memo_api_handoff(self, ensure_data):
        keyword = "acceptance-test-memo"
        body = "前提: デモ用スケジュール条件"
        with get_connection() as conn:
            repo = MemoRepository(conn)
            repo.upsert_memo(keyword, body)
            fetched = repo.get_memo(keyword)
            assert fetched is not None
            assert fetched["body"] == body
            with conn.cursor() as cur:
                cur.execute("DELETE FROM memos WHERE keyword = :kw", {"kw": keyword})
            conn.commit()

    def test_sc5_via_api(self, ensure_data):
        client = TestClient(app)
        keyword = "acceptance-api-memo"
        r = client.put(f"/api/memos/{keyword}", json={"body": "session handoff test"})
        assert r.status_code == 200
        r2 = client.get(f"/api/memos/{keyword}")
        assert r2.status_code == 200
        assert r2.json()["body"] == "session handoff test"


class TestSC6DockerCompose:
    """SC-6: services reachable when compose is up."""

    def test_frontend_health_via_proxy(self):
        try:
            r = httpx.get("http://localhost:8080/api/health", timeout=5.0)
        except Exception:
            pytest.skip("Compose frontend not running on :8080")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_demo_sessions_listed(self, ensure_data):
        client = TestClient(app)
        r = client.get("/api/sessions")
        assert r.status_code == 200
        ids = {s["session_id"] for s in r.json()}
        assert "demo-sched-001" in ids
        assert "demo-vrp-001" in ids
