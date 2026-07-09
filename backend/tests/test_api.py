"""API tests with TestClient."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_problem_schemas():
    response = client.get("/api/problem-schemas")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 4
    ids = {s["problem_schema_id"] for s in data}
    assert "scheduling.interval_job_shop" in ids


def test_get_problem_schema_detail():
    response = client.get("/api/problem-schemas/scheduling.interval_job_shop")
    assert response.status_code == 200
    data = response.json()
    assert "input_tables" in data
    assert data["solution_type"] == "timeline"


def test_get_unknown_schema_404():
    response = client.get("/api/problem-schemas/unknown.schema")
    assert response.status_code == 404


@patch("app.api.sessions.get_connection")
def test_list_sessions_empty(mock_conn):
    conn = MagicMock()
    mock_conn.return_value.__enter__ = MagicMock(return_value=conn)
    mock_conn.return_value.__exit__ = MagicMock(return_value=False)
    with patch("app.api.sessions.SessionRepository") as Repo:
        Repo.return_value.list_sessions.return_value = []
        response = client.get("/api/sessions")
    assert response.status_code == 200
    assert response.json() == []


@patch("app.api.solve.get_connection")
def test_solve_invalid_solver(mock_conn):
    conn = MagicMock()
    mock_conn.return_value.__enter__ = MagicMock(return_value=conn)
    mock_conn.return_value.__exit__ = MagicMock(return_value=False)
    with patch("app.api.solve.SessionRepository") as Repo:
        Repo.return_value.get_session.return_value = {"session_id": "s1"}
        response = client.post(
            "/api/sessions/s1/solve",
            json={"problem_schema": "routing.basic_vrp", "solver": "cp_sat"},
        )
    assert response.status_code == 400
