"""Tests for CSV input upload."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from app.schema_registry import get_registry


@patch("app.db.input_repository.SessionInputRepository.insert_row")
@patch("app.db.input_repository.SessionInputRepository.delete_all_rows")
def test_insert_csv_replaces_existing_rows(mock_delete_all_rows, mock_insert_row):
    from app.db.input_repository import SessionInputRepository

    schema = get_registry().require("scheduling.interval_job_shop")
    repo = SessionInputRepository(MagicMock())
    csv_content = "task_id,name,priority\n0,task-0,3\n1,task-1,2\n"

    result = repo.insert_csv("s1", "tasks", schema, csv_content)

    mock_delete_all_rows.assert_called_once_with("s1", "tasks", schema)
    assert mock_insert_row.call_count == 2
    assert result["inserted"] == 2
    assert result["errors"] == []
