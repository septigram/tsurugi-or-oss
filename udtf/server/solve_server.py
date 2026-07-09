#!/usr/bin/env python3
"""gRPC Server Streaming UDTF server for Solve."""

from __future__ import annotations

import argparse
import logging
import sys
from concurrent import futures
from pathlib import Path

import grpc

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_REPO_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "backend"))
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from app.config import settings
from app.db.connection import get_connection
from app.db.solution_repository import new_run_id
from app.models.solve import SolveParams
from app.solve.engine import execute_solver

from udtf.server import solve_pb2, solve_pb2_grpc, verify_solvers_pb2_grpc
from udtf.server.row_mapper import map_row_to_proto
from udtf.server.verify_server import VerifySolversServiceServicer

logger = logging.getLogger(__name__)


class SolveServiceServicer(solve_pb2_grpc.SolveServiceServicer):
    def Solve(self, request, context):
        solver = request.solver if request.solver else None
        max_time = request.max_time_seconds or settings.default_max_time_seconds
        run_id = new_run_id()
        try:
            with get_connection() as conn:
                result, _, _ = execute_solver(
                    conn,
                    session_id=request.session_id,
                    problem_schema_id=request.problem_schema,
                    solver=solver,
                    params=SolveParams(max_time_seconds=max_time),
                )
        except Exception as exc:
            logger.exception("solve failed")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(exc))
            return

        objective = result.objective_value if result.objective_value is not None else 0.0
        for i, row in enumerate(result.rows):
            fields = map_row_to_proto(row, request.problem_schema)
            yield solve_pb2.SolveResponse(
                run_id=run_id,
                status=result.status,
                objective_value=objective,
                row_index=i,
                **fields,
            )
        if not result.rows:
            yield solve_pb2.SolveResponse(
                run_id=run_id,
                status=result.status,
                objective_value=objective,
                row_index=0,
            )


def serve(host: str, port: int) -> None:
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
    solve_pb2_grpc.add_SolveServiceServicer_to_server(SolveServiceServicer(), server)
    verify_solvers_pb2_grpc.add_VerifySolversServiceServicer_to_server(
        VerifySolversServiceServicer(), server
    )
    listen_addr = f"{host}:{port}"
    server.add_insecure_port(listen_addr)
    server.start()
    logger.info("UDTF Solve server listening on %s", listen_addr)
    server.wait_for_termination()


def main() -> int:
    parser = argparse.ArgumentParser(description="Tsurugi-or Solve UDTF gRPC server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=50051)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    serve(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
