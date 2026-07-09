-- routing.basic_vrp の UDTF 求解例（FR-074）
SELECT r.vehicle_id, r.stop_sequence, r.node_id, r.cumulative_distance, r.objective_value
FROM (
  SELECT 'demo-vrp-001' AS session_id,
         'routing.basic_vrp' AS problem_schema,
         'routing' AS solver,
         CAST(30 AS INT) AS max_time_seconds
) AS p
APPLY Solve(p.session_id, p.problem_schema, p.solver, p.max_time_seconds) AS r;
