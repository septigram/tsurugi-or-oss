"""Tests for generate_sample CLI."""

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
GENERATE_SCRIPT = REPO_ROOT / "tools" / "generate_sample.py"
PYTHON = sys.executable


def _run_generate(schema: str) -> dict:
    result = subprocess.run(
        [PYTHON, str(GENERATE_SCRIPT), "--schema", schema],
        capture_output=True,
        text=True,
        check=True,
        cwd=str(REPO_ROOT),
    )
    return json.loads(result.stdout)


def test_generate_job_shop_schema():
    data = _run_generate("scheduling.interval_job_shop")
    assert "tasks" in data
    assert "operations" in data
    assert len(data["tasks"]) == 20


def test_generate_vrp_schema():
    data = _run_generate("routing.basic_vrp")
    assert len(data["nodes"]) == 50
    assert len(data["vehicles"]) == 10


def test_generate_reschedule_has_fixed():
    data = _run_generate("scheduling.interval_job_shop_reschedule")
    assert "fixed_intervals" in data
    assert "fixed_assignments" in data


def test_generate_csv_format(tmp_path):
    result = subprocess.run(
        [
            PYTHON,
            str(GENERATE_SCRIPT),
            "--schema",
            "scheduling.interval_job_shop",
            "--format",
            "csv",
            "--output-dir",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        check=True,
        cwd=str(REPO_ROOT),
    )
    assert (tmp_path / "tasks.csv").is_file()
    assert (tmp_path / "operations.csv").is_file()
    assert result.returncode == 0
