"""Basic CVRP adapter using OR-Tools Routing."""

from __future__ import annotations

import math
from typing import Any

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from app.models.solve import SolveParams, SolveResult


def _euclidean_distance(x1: float, y1: float, x2: float, y2: float) -> int:
  return int(math.hypot(x2 - x1, y2 - y1) * 100)


class BasicVrpAdapter:
  """Capacity-constrained VRP with Euclidean distances from node coordinates."""

  def solve(
      self,
      input_data: dict[str, list[dict[str, Any]]],
      params: SolveParams,
  ) -> SolveResult:
    nodes = input_data.get("nodes", [])
    vehicles = input_data.get("vehicles", [])

    if not nodes or not vehicles:
      return SolveResult(
          status="INFEASIBLE",
          objective_value=None,
          solution_type="route_2d",
          rows=[],
      )

    node_list = sorted(nodes, key=lambda n: int(n["node_id"]))
    node_index = {int(n["node_id"]): i for i, n in enumerate(node_list)}
    num_nodes = len(node_list)
    num_vehicles = len(vehicles)

    dist_matrix: list[list[int]] = []
    for i, ni in enumerate(node_list):
      row = []
      for j, nj in enumerate(node_list):
        if i == j:
          row.append(0)
        else:
          row.append(
              _euclidean_distance(
                  float(ni["x"]),
                  float(ni["y"]),
                  float(nj["x"]),
                  float(nj["y"]),
              )
          )
      dist_matrix.append(row)

    demands = [int(n["demand"]) for n in node_list]
    vehicle_capacities = [int(v["capacity"]) for v in vehicles]
    depot_node_id = int(vehicles[0]["depot_node_id"])
    depot_index = node_index[depot_node_id]

    manager = pywrapcp.RoutingIndexManager(num_nodes, num_vehicles, depot_index)
    routing = pywrapcp.RoutingModel(manager)

    def distance_callback(from_index: int, to_index: int) -> int:
      from_node = manager.IndexToNode(from_index)
      to_node = manager.IndexToNode(to_index)
      return dist_matrix[from_node][to_node]

    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    def demand_callback(from_index: int) -> int:
      from_node = manager.IndexToNode(from_index)
      return demands[from_node]

    demand_callback_index = routing.RegisterUnaryTransitCallback(demand_callback)
    routing.AddDimensionWithVehicleCapacity(
        demand_callback_index,
        0,
        vehicle_capacities,
        True,
        "Capacity",
    )

    search_params = pywrapcp.DefaultRoutingSearchParameters()
    search_params.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    search_params.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GREEDY_DESCENT
    )
    search_params.time_limit.seconds = params.max_time_seconds
    search_params.solution_limit = 1

    solution = routing.SolveWithParameters(search_params)

    if solution is None:
      return SolveResult(
          status="INFEASIBLE",
          objective_value=None,
          solution_type="route_2d",
          rows=[],
      )

    total_distance = solution.ObjectiveValue()
    rows: list[dict[str, Any]] = []

    for vehicle_idx, vehicle in enumerate(vehicles):
      vehicle_id = int(vehicle["vehicle_id"])
      index = routing.Start(vehicle_idx)
      stop_sequence = 0
      cumulative = 0
      route_distance = 0
      prev_index = index

      while not routing.IsEnd(index):
        node = manager.IndexToNode(index)
        node_id = int(node_list[node]["node_id"])
        if stop_sequence > 0:
          route_distance += routing.GetArcCostForVehicle(prev_index, index, vehicle_idx)
        cumulative = route_distance
        rows.append(
            {
                "vehicle_id": vehicle_id,
                "stop_sequence": stop_sequence,
                "node_id": node_id,
                "cumulative_distance": cumulative / 100.0,
            }
        )
        prev_index = index
        index = solution.Value(routing.NextVar(index))
        stop_sequence += 1

      # Return to depot
      end_node = manager.IndexToNode(index)
      node_id = int(node_list[end_node]["node_id"])
      route_distance += routing.GetArcCostForVehicle(prev_index, index, vehicle_idx)
      rows.append(
          {
              "vehicle_id": vehicle_id,
              "stop_sequence": stop_sequence,
              "node_id": node_id,
              "cumulative_distance": route_distance / 100.0,
          }
      )

    return SolveResult(
        status="OPTIMAL",
        objective_value=total_distance / 100.0,
        solution_type="route_2d",
        rows=rows,
    )
