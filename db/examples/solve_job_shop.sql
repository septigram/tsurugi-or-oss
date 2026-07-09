-- scheduling.interval_job_shop の UDTF 求解例（FR-074）
SELECT r.task_id, r.sequence, r.resource_id, r.start_time, r.end_time, r.objective_value
FROM (
  SELECT 'demo-sched-001' AS session_id,
         'scheduling.interval_job_shop' AS problem_schema,
         'cp_sat' AS solver,
         CAST(30 AS INT) AS max_time_seconds
) AS p
APPLY Solve(p.session_id, p.problem_schema, p.solver, p.max_time_seconds) AS r;
