"""Map solve result rows to UDTF proto fields."""

from __future__ import annotations

from typing import Any


def map_row_to_proto(row: dict[str, Any], problem_schema: str) -> dict[str, Any]:
    if problem_schema.startswith("routing."):
        return {
            "vehicle_id": int(row.get("vehicle_id", 0)),
            "stop_sequence": int(row.get("stop_sequence", 0)),
            "node_id": int(row.get("node_id", 0)),
            "cumulative_distance": float(row.get("cumulative_distance", 0.0)),
        }
    if problem_schema.startswith("packing."):
        return {
            "box_id": int(row.get("box_id", 0)),
            "type_id": int(row.get("type_id", 0)),
            "x": int(row.get("x", 0)),
            "y": int(row.get("y", 0)),
            "z": int(row.get("z", 0)),
            "box_width": int(row.get("width", 0)),
            "box_height": int(row.get("height", 0)),
            "box_depth": int(row.get("depth", 0)),
        }
    return {
        "task_id": int(row.get("task_id", 0)),
        "sequence": int(row.get("sequence", 0)),
        "resource_id": int(row.get("resource_id", 0)),
        "start_time": int(row.get("start_time", 0)),
        "end_time": int(row.get("end_time", 0)),
    }
