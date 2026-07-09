"""3D container packing adapter using CP-SAT."""

from __future__ import annotations

from itertools import combinations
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


def _expand_boxes(box_types: list[dict[str, Any]]) -> list[dict[str, Any]]:
    boxes: list[dict[str, Any]] = []
    box_id = 0
    for bt in sorted(box_types, key=lambda r: int(r["type_id"])):
        type_id = int(bt["type_id"])
        w = int(bt["width"])
        h = int(bt["height"])
        d = int(bt["depth"])
        qty = int(bt["quantity"])
        label = bt.get("label", f"type-{type_id}")
        for _ in range(qty):
            boxes.append(
                {
                    "box_id": box_id,
                    "type_id": type_id,
                    "width": w,
                    "height": h,
                    "depth": d,
                    "label": label,
                }
            )
            box_id += 1
    return boxes


def _link_rotation_dims(
    model: cp_model.CpModel,
    rot: cp_model.IntVar,
    w: int,
    d: int,
) -> tuple[cp_model.IntVar, cp_model.IntVar]:
    depth_x = model.NewIntVar(min(w, d), max(w, d), "")
    width_y = model.NewIntVar(min(w, d), max(w, d), "")
    if w == d:
        model.Add(depth_x == w)
        model.Add(width_y == w)
    else:
        model.Add(depth_x == d).OnlyEnforceIf(rot.Not())
        model.Add(depth_x == w).OnlyEnforceIf(rot)
        model.Add(width_y == w).OnlyEnforceIf(rot.Not())
        model.Add(width_y == d).OnlyEnforceIf(rot)
    return depth_x, width_y


def _add_non_overlap_pair(
    model: cp_model.CpModel,
    a: dict[str, Any],
    b: dict[str, Any],
) -> None:
  i, j = a["idx"], b["idx"]
  sep: list[cp_model.IntVar] = []
  for name, dim_a, dim_b in (
      ("x", "depth_x", "depth_x"),
      ("y", "width_y", "width_y"),
      ("z", "height_z", "height_z"),
  ):
    lit_a = model.NewBoolVar(f"sep_{name}_{i}_{j}_a")
    lit_b = model.NewBoolVar(f"sep_{name}_{i}_{j}_b")
    model.Add(a["pos"][name] + a[dim_a] <= b["pos"][name]).OnlyEnforceIf(lit_a)
    model.Add(b["pos"][name] + b[dim_b] <= a["pos"][name]).OnlyEnforceIf(lit_b)
    sep.extend([lit_a, lit_b])
  model.AddBoolOr(sep)


class Container3dAdapter:
    """Packs boxes into a rectangular container minimizing max occupied x."""

    def solve(
        self,
        input_data: dict[str, list[dict[str, Any]]],
        params: SolveParams,
    ) -> SolveResult:
        containers = input_data.get("container", [])
        box_types = input_data.get("box_types", [])
        if len(containers) != 1 or not box_types:
            return SolveResult(
                status="INFEASIBLE",
                objective_value=None,
                solution_type="packing_3d",
                rows=[],
            )

        c = containers[0]
        cw = int(c["width"])
        ch = int(c["height"])
        cd = int(c["depth"])
        boxes = _expand_boxes(box_types)
        if not boxes:
            return SolveResult(
                status="INFEASIBLE",
                objective_value=None,
                solution_type="packing_3d",
                rows=[],
            )

        model = cp_model.CpModel()
        placements: list[dict[str, Any]] = []
        x_ends: list[cp_model.IntVar] = []

        for box in boxes:
            i = box["box_id"]
            w = int(box["width"])
            h = int(box["height"])
            d = int(box["depth"])
            rot = model.NewBoolVar(f"rot_{i}")
            depth_x, width_y = _link_rotation_dims(model, rot, w, d)

            x = model.NewIntVar(0, cd, f"x_{i}")
            y = model.NewIntVar(0, cw, f"y_{i}")
            z = model.NewIntVar(0, ch, f"z_{i}")
            x_end = model.NewIntVar(0, cd, f"x_end_{i}")

            model.Add(x_end == x + depth_x)
            model.Add(x + depth_x <= cd)
            model.Add(y + width_y <= cw)
            model.Add(z + h <= ch)
            x_ends.append(x_end)

            placements.append(
                {
                    "idx": i,
                    "box": box,
                    "rot": rot,
                    "pos": {"x": x, "y": y, "z": z},
                    "depth_x": depth_x,
                    "width_y": width_y,
                    "height_z": h,
                    "w": w,
                    "h": h,
                    "d": d,
                }
            )

        for a, b in combinations(placements, 2):
            _add_non_overlap_pair(model, a, b)

        max_occupied_x = model.NewIntVar(0, cd, "max_occupied_x")
        model.AddMaxEquality(max_occupied_x, x_ends)
        model.Minimize(max_occupied_x)

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = float(params.max_time_seconds)
        status_code = solver.Solve(model)
        status = _TERMINAL_STATUSES.get(status_code, "UNKNOWN")

        rows: list[dict[str, Any]] = []
        if status in ("OPTIMAL", "FEASIBLE"):
            for p in placements:
                box = p["box"]
                w, h, d = p["w"], p["h"], p["d"]
                rotated = solver.BooleanValue(p["rot"]) if w != d else False
                rows.append(
                    {
                        "box_id": box["box_id"],
                        "type_id": box["type_id"],
                        "x": solver.Value(p["pos"]["x"]),
                        "y": solver.Value(p["pos"]["y"]),
                        "z": solver.Value(p["pos"]["z"]),
                        "width": d if rotated else w,
                        "height": h,
                        "depth": w if rotated else d,
                    }
                )
            rows.sort(key=lambda r: r["box_id"])

        objective = None
        if status in ("OPTIMAL", "FEASIBLE"):
            objective = float(solver.ObjectiveValue())

        return SolveResult(
            status=status,
            objective_value=objective,
            solution_type="packing_3d",
            rows=rows,
        )
