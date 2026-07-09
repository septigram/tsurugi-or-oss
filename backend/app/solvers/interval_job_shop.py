"""Interval job shop scheduling adapter using CP-SAT."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from ortools.sat.python import cp_model

from app.models.solve import SolveParams, SolveResult

_TERMINAL_STATUSES = {
    cp_model.OPTIMAL: "OPTIMAL",
    cp_model.FEASIBLE: "FEASIBLE",
    cp_model.INFEASIBLE: "INFEASIBLE",
    cp_model.MODEL_INVALID: "MODEL_INVALID",
    cp_model.UNKNOWN: "UNKNOWN",
}


class IntervalJobShopAdapter:
  """Schedules operations on resources with optional fixed intervals/assignments."""

  def solve(
      self,
      input_data: dict[str, list[dict[str, Any]]],
      params: SolveParams,
  ) -> SolveResult:
    tasks = input_data.get("tasks", [])
    operations = input_data.get("operations", [])
    fixed_intervals = input_data.get("fixed_intervals", [])
    fixed_assignments = input_data.get("fixed_assignments", [])

    if not operations:
      return SolveResult(
          status="INFEASIBLE",
          objective_value=None,
          solution_type="timeline",
          rows=[],
      )

    horizon = sum(int(op["duration"]) for op in operations) + sum(
        int(fi["end_time"]) - int(fi["start_time"]) for fi in fixed_intervals
    )
    horizon = max(horizon, 1)

    model = cp_model.CpModel()
    op_vars: dict[tuple[int, int], tuple[cp_model.IntVar, cp_model.IntVar, cp_model.IntervalVar]] = {}

    for op in operations:
      task_id = int(op["task_id"])
      sequence = int(op["sequence"])
      duration = int(op["duration"])
      start = model.NewIntVar(0, horizon, f"start_{task_id}_{sequence}")
      end = model.NewIntVar(0, horizon, f"end_{task_id}_{sequence}")
      interval = model.NewIntervalVar(start, duration, end, f"interval_{task_id}_{sequence}")
      op_vars[(task_id, sequence)] = (start, end, interval)

    # Precedence within each task
    ops_by_task: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for op in operations:
      ops_by_task[int(op["task_id"])].append(op)
    for task_ops in ops_by_task.values():
      sorted_ops = sorted(task_ops, key=lambda o: int(o["sequence"]))
      for prev_op, next_op in zip(sorted_ops, sorted_ops[1:]):
        prev_key = (int(prev_op["task_id"]), int(prev_op["sequence"]))
        next_key = (int(next_op["task_id"]), int(next_op["sequence"]))
        model.Add(op_vars[next_key][0] >= op_vars[prev_key][1])

    # Fixed assignments
    fixed_keys: set[tuple[int, int]] = set()
    for fa in fixed_assignments:
      task_id = int(fa["task_id"])
      sequence = int(fa["sequence"])
      start_time = int(fa["start_time"])
      end_time = int(fa["end_time"])
      key = (task_id, sequence)
      fixed_keys.add(key)
      start, end, _ = op_vars[key]
      model.Add(start == start_time)
      model.Add(end == end_time)

    # Resource no-overlap including blocked intervals
    ops_by_resource: dict[int, list[cp_model.IntervalVar]] = defaultdict(list)
    for op in operations:
      resource_id = int(op["resource_id"])
      key = (int(op["task_id"]), int(op["sequence"]))
      ops_by_resource[resource_id].append(op_vars[key][2])

    for fi in fixed_intervals:
      resource_id = int(fi["resource_id"])
      start_time = int(fi["start_time"])
      end_time = int(fi["end_time"])
      duration = end_time - start_time
      if duration <= 0:
        continue
      blocked = model.NewIntervalVar(
          start_time,
          duration,
          end_time,
          f"blocked_{resource_id}_{start_time}",
      )
      ops_by_resource[resource_id].append(blocked)

    for resource_intervals in ops_by_resource.values():
      if len(resource_intervals) > 1:
        model.AddNoOverlap(resource_intervals)

    # Makespan minimization
    all_ends = [op_vars[k][1] for k in op_vars]
    makespan = model.NewIntVar(0, horizon, "makespan")
    model.AddMaxEquality(makespan, all_ends)
    model.Minimize(makespan)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(params.max_time_seconds)
    status_code = solver.Solve(model)
    status = _TERMINAL_STATUSES.get(status_code, "UNKNOWN")

    rows: list[dict[str, Any]] = []
    if status in ("OPTIMAL", "FEASIBLE"):
      op_lookup = {(int(o["task_id"]), int(o["sequence"])): o for o in operations}
      for (task_id, sequence), (start, end, _) in sorted(op_vars.items()):
        op = op_lookup[(task_id, sequence)]
        rows.append(
            {
                "task_id": task_id,
                "sequence": sequence,
                "resource_id": int(op["resource_id"]),
                "start_time": solver.Value(start),
                "end_time": solver.Value(end),
            }
        )

    objective = None
    if status in ("OPTIMAL", "FEASIBLE"):
      objective = float(solver.ObjectiveValue())

    return SolveResult(
        status=status,
        objective_value=objective,
        solution_type="timeline",
        rows=rows,
    )
