"""Tests for UDTF row mapping."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from udtf.server.row_mapper import map_row_to_proto


def test_scheduling_row_mapping():
    row = {"task_id": 1, "sequence": 0, "resource_id": 2, "start_time": 0, "end_time": 5}
    fields = map_row_to_proto(row, "scheduling.interval_job_shop")
    assert fields["task_id"] == 1
    assert fields["end_time"] == 5


def test_vrp_row_mapping():
    row = {"vehicle_id": 0, "stop_sequence": 1, "node_id": 3, "cumulative_distance": 12.5}
    fields = map_row_to_proto(row, "routing.basic_vrp")
    assert fields["node_id"] == 3
    assert fields["cumulative_distance"] == 12.5


def test_packing_row_mapping():
    row = {
        "box_id": 0,
        "type_id": 1,
        "x": 10,
        "y": 20,
        "z": 5,
        "width": 40,
        "height": 30,
        "depth": 50,
    }
    fields = map_row_to_proto(row, "packing.container_3d")
    assert fields["box_width"] == 40
    assert fields["box_depth"] == 50
