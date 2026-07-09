"""Build widget payloads from solve results."""

from __future__ import annotations

from typing import Any


def build_widget_payload(
    solution_type: str,
    rows: list[dict[str, Any]],
    input_data: dict[str, list[dict[str, Any]]],
    meta: dict[str, Any],
) -> dict[str, Any]:
    if solution_type == "timeline":
        return _build_timeline(rows, input_data, meta)
    if solution_type == "route_2d":
        return _build_route_2d(rows, input_data, meta)
    if solution_type == "packing_3d":
        return _build_packing_3d(rows, input_data, meta)
    return _build_table(rows, meta)


def _build_timeline(
    rows: list[dict[str, Any]],
    input_data: dict[str, list[dict[str, Any]]],
    meta: dict[str, Any],
) -> dict[str, Any]:
    tasks = {int(t["task_id"]): t for t in input_data.get("tasks", [])}
    fixed_keys = {
        (int(fa["task_id"]), int(fa["sequence"]))
        for fa in input_data.get("fixed_assignments", [])
    }
    resource_ids = {int(r["resource_id"]) for r in rows}
    intervals: list[dict[str, Any]] = []
    blocked_intervals: list[dict[str, Any]] = []
    horizon = 0
    for row in rows:
        end_time = int(row["end_time"])
        horizon = max(horizon, end_time)
        task_id = int(row["task_id"])
        task = tasks.get(task_id, {})
        name = task.get("name", f"task-{task_id}")
        seq = int(row["sequence"])
        resource_id = int(row["resource_id"])
        resource_ids.add(resource_id)
        intervals.append(
            {
                "resource_id": resource_id,
                "task_id": task_id,
                "sequence": seq,
                "label": f"{name}-{seq}",
                "start_time": int(row["start_time"]),
                "end_time": end_time,
                "kind": "fixed" if (task_id, seq) in fixed_keys else "operation",
            }
        )
    for fi in input_data.get("fixed_intervals", []):
        resource_id = int(fi["resource_id"])
        start_time = int(fi["start_time"])
        end_time = int(fi["end_time"])
        resource_ids.add(resource_id)
        horizon = max(horizon, end_time)
        blocked_intervals.append(
            {
                "resource_id": resource_id,
                "start_time": start_time,
                "end_time": end_time,
                "kind": "blocked",
            }
        )
    resources = [{"resource_id": rid, "label": f"リソース{rid}"} for rid in sorted(resource_ids)]
    return {
        "solution_type": "timeline",
        "meta": meta,
        "horizon": horizon,
        "resources": resources,
        "intervals": intervals,
        "blocked_intervals": blocked_intervals,
    }


def _build_route_2d(
    rows: list[dict[str, Any]],
    input_data: dict[str, list[dict[str, Any]]],
    meta: dict[str, Any],
) -> dict[str, Any]:
    nodes = input_data.get("nodes", [])
    routes_by_vehicle: dict[int, list[int]] = {}
    total_by_vehicle: dict[int, float] = {}
    for row in sorted(rows, key=lambda r: (r["vehicle_id"], r["stop_sequence"])):
        vid = int(row["vehicle_id"])
        routes_by_vehicle.setdefault(vid, []).append(int(row["node_id"]))
        total_by_vehicle[vid] = float(row.get("cumulative_distance", 0))
    routes = [
        {
            "vehicle_id": vid,
            "node_ids": node_ids,
            "total_distance": total_by_vehicle.get(vid, 0),
        }
        for vid, node_ids in sorted(routes_by_vehicle.items())
    ]
    return {
        "solution_type": "route_2d",
        "meta": meta,
        "nodes": nodes,
        "routes": routes,
    }


def _build_packing_3d(
    rows: list[dict[str, Any]],
    input_data: dict[str, list[dict[str, Any]]],
    meta: dict[str, Any],
) -> dict[str, Any]:
    containers = input_data.get("container", [])
    container = containers[0] if containers else {"width": 0, "height": 0, "depth": 0}
    cw = int(container.get("width", 0))
    ch = int(container.get("height", 0))
    cd = int(container.get("depth", 0))

    labels = {
        int(bt["type_id"]): bt.get("label", f"type-{bt['type_id']}")
        for bt in input_data.get("box_types", [])
    }

    boxes: list[dict[str, Any]] = []
    packed_volume = 0
    max_occupied_x = 0
    for row in sorted(rows, key=lambda r: int(r.get("box_id", 0))):
        w = int(row.get("width", 0))
        h = int(row.get("height", 0))
        d = int(row.get("depth", 0))
        x = int(row.get("x", 0))
        packed_volume += w * h * d
        max_occupied_x = max(max_occupied_x, x + d)
        type_id = int(row.get("type_id", 0))
        boxes.append(
            {
                "box_id": int(row.get("box_id", 0)),
                "type_id": type_id,
                "label": labels.get(type_id, f"type-{type_id}"),
                "x": x,
                "y": int(row.get("y", 0)),
                "z": int(row.get("z", 0)),
                "width": w,
                "height": h,
                "depth": d,
            }
        )

    container_volume = cw * ch * cd
    volume_utilization = packed_volume / container_volume if container_volume > 0 else 0.0

    return {
        "solution_type": "packing_3d",
        "meta": meta,
        "container": {"width": cw, "height": ch, "depth": cd},
        "boxes": boxes,
        "metrics": {
            "max_occupied_x": max_occupied_x,
            "front_free_depth": cd - max_occupied_x,
            "packed_count": len(boxes),
            "volume_utilization": round(volume_utilization, 4),
        },
    }


def _build_table(rows: list[dict[str, Any]], meta: dict[str, Any]) -> dict[str, Any]:
    if not rows:
        return {"solution_type": "table", "meta": meta, "columns": [], "rows": []}
    columns = [{"name": k, "type": "string", "label": k} for k in rows[0].keys()]
    table_rows = [[row.get(c["name"]) for c in columns] for row in rows]
    return {
        "solution_type": "table",
        "meta": meta,
        "columns": columns,
        "rows": table_rows,
    }
