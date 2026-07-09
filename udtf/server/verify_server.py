"""gRPC Server Streaming handler for VerifySolvers UDTF."""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_REPO_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "backend"))
if str(_REPO_ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "tools"))

from app.config import settings
from app.models.solve import SolveParams
from app.schema_registry import get_registry
from generate_sample import GENERATORS
from udtf.server import verify_solvers_pb2, verify_solvers_pb2_grpc

logger = logging.getLogger(__name__)


class VerifySolversServiceServicer(verify_solvers_pb2_grpc.VerifySolversServiceServicer):
    def VerifySolvers(self, request, context):
        max_time = request.max_time_seconds or settings.default_max_time_seconds
        registry = get_registry()
        params = SolveParams(max_time_seconds=max_time)

        for schema in registry.list_all():
            schema_id = schema.problem_schema_id
            generator = GENERATORS.get(schema_id)
            if generator is None:
                yield verify_solvers_pb2.VerifySolversResponse(
                    problem_schema=schema_id,
                    solver="",
                    status="SKIP",
                    objective_value=0.0,
                    row_count=0,
                    elapsed_seconds=0.0,
                    ok=0,
                )
                continue

            input_data = generator()
            adapter = schema.load_adapter()
            solver_name = schema.resolve_solver(None)
            start = time.perf_counter()
            try:
                result = adapter.solve(input_data, params)
            except Exception:
                logger.exception("verify failed for %s", schema_id)
                elapsed = time.perf_counter() - start
                yield verify_solvers_pb2.VerifySolversResponse(
                    problem_schema=schema_id,
                    solver=solver_name,
                    status="ERROR",
                    objective_value=0.0,
                    row_count=0,
                    elapsed_seconds=elapsed,
                    ok=0,
                )
                continue

            elapsed = time.perf_counter() - start
            ok_status = result.status in ("OPTIMAL", "FEASIBLE")
            ok_time = elapsed <= max_time
            ok = 1 if ok_status and ok_time else 0
            yield verify_solvers_pb2.VerifySolversResponse(
                problem_schema=schema_id,
                solver=solver_name,
                status=result.status,
                objective_value=result.objective_value or 0.0,
                row_count=len(result.rows),
                elapsed_seconds=elapsed,
                ok=ok,
            )
