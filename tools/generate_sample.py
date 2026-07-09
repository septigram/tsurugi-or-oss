#!/usr/bin/env python3
"""Generate sample input data for problem schemas."""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from pathlib import Path

# Allow running from repo root without editable install
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "backend"))


def generate_job_shop(num_tasks: int = 20, num_resources: int = 10, seed: int = 42) -> dict:
    rng = random.Random(seed)
    tasks = [
        {"task_id": i, "name": f"task-{i}", "priority": rng.randint(1, 5)}
        for i in range(num_tasks)
    ]
    operations = []
    for task_id in range(num_tasks):
        num_ops = rng.randint(2, min(4, num_resources))
        resource_ids = rng.sample(range(num_resources), num_ops)
        for seq, resource_id in enumerate(resource_ids):
            operations.append(
                {
                    "task_id": task_id,
                    "sequence": seq,
                    "resource_id": resource_id,
                    "duration": rng.randint(3, 15),
                }
            )
    return {"tasks": tasks, "operations": operations}


def generate_reschedule(seed: int = 42) -> dict:
    data = generate_job_shop(num_tasks=10, num_resources=5, seed=seed)
    fixed_assignments = []
    for op in data["operations"]:
        if op["task_id"] == 0 and op["sequence"] == 0:
            fixed_assignments.append(
                {
                    "task_id": op["task_id"],
                    "sequence": op["sequence"],
                    "start_time": 0,
                    "end_time": op["duration"],
                }
            )
    fixed_intervals = [{"resource_id": 2, "start_time": 20, "end_time": 35}]
    data["fixed_assignments"] = fixed_assignments
    data["fixed_intervals"] = fixed_intervals
    return data


def generate_vrp(num_nodes: int = 50, num_vehicles: int = 10, seed: int = 42) -> dict:
    rng = random.Random(seed)
    nodes = [
        {
            "node_id": 0,
            "name": "デポ",
            "x": 50.0,
            "y": 50.0,
            "demand": 0,
        }
    ]
    for i in range(1, num_nodes):
        nodes.append(
            {
                "node_id": i,
                "name": f"node-{i}",
                "x": round(rng.uniform(0, 100), 2),
                "y": round(rng.uniform(0, 100), 2),
                "demand": rng.randint(1, 10),
            }
        )
    vehicles = []
    total_demand = sum(int(n["demand"]) for n in nodes if int(n["node_id"]) != 0)
    per_vehicle_capacity = max(100, (total_demand + num_vehicles - 1) // num_vehicles + 20)
    for v in range(num_vehicles):
        vehicles.append(
            {
                "vehicle_id": v,
                "capacity": per_vehicle_capacity,
                "depot_node_id": 0,
            }
        )
    return {"nodes": nodes, "vehicles": vehicles}


def generate_container_3d(seed: int = 42) -> dict:
    _ = seed  # fixed demo dimensions; seed reserved for future variation
    return {
        "container": [{"width": 240, "height": 200, "depth": 600}],
        "box_types": [
            {"type_id": 1, "width": 80, "height": 60, "depth": 100, "quantity": 8, "label": "large"},
            {"type_id": 2, "width": 60, "height": 50, "depth": 80, "quantity": 12, "label": "medium"},
            {"type_id": 3, "width": 50, "height": 40, "depth": 60, "quantity": 15, "label": "med-small"},
            {"type_id": 4, "width": 40, "height": 30, "depth": 50, "quantity": 10, "label": "small"},
            {"type_id": 5, "width": 30, "height": 25, "depth": 40, "quantity": 5, "label": "tiny"},
        ],
    }


GENERATORS = {
    "scheduling.interval_job_shop": lambda seed=42: generate_job_shop(seed=seed),
    "scheduling.interval_job_shop_reschedule": lambda seed=42: generate_reschedule(seed=seed),
    "routing.basic_vrp": lambda seed=42: generate_vrp(seed=seed),
    "packing.container_3d": lambda seed=42: generate_container_3d(seed=seed),
}


def generate_data(schema_id: str, seed: int = 42) -> dict:
    gen = GENERATORS.get(schema_id)
    if gen is None:
        raise ValueError(f"No generator for schema: {schema_id}")
    return gen(seed=seed)


def write_csv_files(data: dict, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for table_name, rows in data.items():
        if not rows:
            continue
        path = output_dir / f"{table_name}.csv"
        fieldnames = list(rows[0].keys())
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        print(f"Wrote {path}")


def load_into_session(session_id: str, schema_id: str, data: dict, replace: bool = False) -> None:
    from app.db import SessionInputRepository, SessionRepository, get_connection
    from app.db.naming import session_table_name
    from app.schema_registry import get_registry

    registry = get_registry()
    schema = registry.require(schema_id)
    with get_connection() as conn:
        session_repo = SessionRepository(conn)
        session = session_repo.get_session(session_id)
        if session is None:
            raise SystemExit(f"Session not found: {session_id}")
        if session.get("problem_schema_id") and session["problem_schema_id"] != schema_id:
            print(
                f"Warning: session problem_schema_id={session['problem_schema_id']} "
                f"differs from --schema={schema_id}",
                file=sys.stderr,
            )
        input_repo = SessionInputRepository(conn)
        input_repo.create_tables(session_id, schema)
        if replace:
            with conn.cursor() as cur:
                for table in schema.input_tables:
                    tname = session_table_name(session_id, table.logical_name)
                    try:
                        cur.execute(f"DELETE FROM {tname}")
                    except Exception:
                        pass
            conn.commit()
        for table_name, rows in data.items():
            for row in rows:
                input_repo.insert_row(session_id, table_name, schema, row)
    print(f"Loaded sample data into session {session_id} ({schema_id})")


def main() -> int:
    from app.schema_registry import get_registry

    parser = argparse.ArgumentParser(description="Generate sample input data for a problem schema")
    parser.add_argument(
        "--schema",
        required=True,
        help="problem_schema_id (e.g. scheduling.interval_job_shop)",
    )
    parser.add_argument("--output", "-o", help="Output JSON file path (default: stdout)")
    parser.add_argument("--output-dir", help="Output directory for CSV files (--format csv)")
    parser.add_argument("--format", choices=["json", "csv"], default="json", help="Output format")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--session-id", help="Load generated data into session input tables")
    parser.add_argument(
        "--replace",
        action="store_true",
        help="With --session-id, delete existing rows before insert",
    )
    args = parser.parse_args()

    registry = get_registry()
    schema = registry.get(args.schema)
    if schema is None:
        print(f"Unknown schema: {args.schema}", file=sys.stderr)
        return 1

    try:
        data = generate_data(args.schema, seed=args.seed)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.session_id:
        load_into_session(args.session_id, args.schema, data, replace=args.replace)
        return 0

    if args.format == "csv":
        out_dir = Path(args.output_dir) if args.output_dir else Path.cwd() / args.schema
        write_csv_files(data, out_dir)
        return 0

    output = json.dumps(data, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
