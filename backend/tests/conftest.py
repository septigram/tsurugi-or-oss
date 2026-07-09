"""Shared test fixtures."""

from __future__ import annotations

SMALL_JOB_SHOP = {
    "tasks": [
        {"task_id": 0, "name": "A", "priority": 1},
        {"task_id": 1, "name": "B", "priority": 1},
    ],
    "operations": [
        {"task_id": 0, "sequence": 0, "resource_id": 0, "duration": 3},
        {"task_id": 0, "sequence": 1, "resource_id": 1, "duration": 2},
        {"task_id": 1, "sequence": 0, "resource_id": 1, "duration": 4},
        {"task_id": 1, "sequence": 1, "resource_id": 0, "duration": 2},
    ],
}

SMALL_VRP = {
    "nodes": [
        {"node_id": 0, "name": "depot", "x": 0.0, "y": 0.0, "demand": 0},
        {"node_id": 1, "name": "a", "x": 10.0, "y": 0.0, "demand": 5},
        {"node_id": 2, "name": "b", "x": 0.0, "y": 10.0, "demand": 5},
        {"node_id": 3, "name": "c", "x": 10.0, "y": 10.0, "demand": 5},
    ],
    "vehicles": [
        {"vehicle_id": 0, "capacity": 20, "depot_node_id": 0},
        {"vehicle_id": 1, "capacity": 20, "depot_node_id": 0},
    ],
}
