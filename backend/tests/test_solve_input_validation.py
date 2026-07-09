"""Tests for solve input validation."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.schema_registry import get_registry
from app.solve.errors import SolveInputError
from app.solve.pipeline import SolvePipeline


def test_job_shop_allows_empty_optional_fixed_tables():
    schema = get_registry().require("scheduling.interval_job_shop")
    pipeline = SolvePipeline(MagicMock())
    input_data = {
        "tasks": [{"task_id": 0}],
        "operations": [{"task_id": 0, "sequence": 0, "resource_id": 0, "duration": 1}],
        "fixed_intervals": [],
        "fixed_assignments": [],
    }
    pipeline._input_repo = MagicMock()
    pipeline._input_repo.read_all_input.return_value = input_data

    assert pipeline._read_and_validate_input("demo-sched-001", schema) == input_data


def test_job_shop_requires_tasks_and_operations():
    schema = get_registry().require("scheduling.interval_job_shop")
    pipeline = SolvePipeline(MagicMock())
    pipeline._input_repo = MagicMock()
    pipeline._input_repo.read_all_input.return_value = {
        "tasks": [],
        "operations": [],
        "fixed_intervals": [],
        "fixed_assignments": [],
    }

    with pytest.raises(SolveInputError, match="tasks"):
        pipeline._read_and_validate_input("demo-sched-001", schema)
