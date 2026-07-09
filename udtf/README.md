# UDTF Solve / VerifySolvers サーバー

Tsurugi から `APPLY Solve(...)` / `APPLY VerifySolvers(...)` で OR-Tools 求解を呼び出す gRPC Server Streaming サーバー。

## 構成

| ファイル | 説明 |
|----------|------|
| `proto/solve.proto` | Solve gRPC 定義（4 引数） |
| `proto/verify_solvers.proto` | VerifySolvers gRPC 定義（1 引数） |
| `server/solve_server.py` | gRPC サーバー（Solve + VerifySolvers） |
| `server/verify_server.py` | VerifySolvers ハンドラ |
| `server/row_mapper.py` | 解行 → proto 列マッピング |

OR-Tools 実行は `backend/app/solve/engine.py` の `execute_solver()` のみが担う。REST/AI は backend が `APPLY Solve` を発行する（FR-072）。

## int32 引数と CAST

proto `int32` は Tsurugi 上 **INT4**。SQL の整数リテラル `30` は **BIGINT** になるため、`APPLY Solve(..., 30)` は型不一致で失敗する。**`CAST(n AS INT)`** を使う。詳細は [docs/internals/report-udtf-bug.md](../docs/internals/report-udtf-bug.md)。

## proto 再生成

```bash
source wenv/bin/activate
python -m grpc_tools.protoc -I udtf/proto --python_out=udtf/server --grpc_python_out=udtf/server udtf/proto/solve.proto
python -m grpc_tools.protoc -I udtf/proto --python_out=udtf/server --grpc_python_out=udtf/server udtf/proto/verify_solvers.proto
```

生成後、`*_pb2_grpc.py` の import を `from . import ...` に修正する。

## 起動

```bash
source wenv/bin/activate
pip install -e backend
pip install ortools>=9.10
python udtf/server/solve_server.py --host 0.0.0.0 --port 50051
```

## Tsurugi プラグイン登録（plugin-builder）

1. Tsurugi を停止する（プラグイン配置は停止中が前提）
2. `docker compose build plugin-builder`（proto 変更後は必須）
3. `docker compose --profile tools run --rm plugin-builder`
4. 成果物はボリューム `tsurugi-plugins`（**`/usr/lib/tsurugi/var/plugins`**）へ配置
5. `docker compose up -d tsurugi` で再起動

## SQL 例

```sql
SELECT r.task_id, r.objective_value
FROM (
  SELECT 'demo-sched-001' AS session_id,
         'scheduling.interval_job_shop' AS problem_schema,
         'cp_sat' AS solver,
         CAST(30 AS INT) AS max_time_seconds
) AS p
APPLY Solve(p.session_id, p.problem_schema, p.solver, p.max_time_seconds) AS r;
```

VerifySolvers:

```sql
SELECT v.problem_schema, v.ok
FROM (SELECT CAST(30 AS INT) AS max_time_seconds) AS p
APPLY VerifySolvers(p.max_time_seconds) AS v;
```

## 検証 CLI

```bash
python tools/verify_solvers.py
pytest backend/tests/test_apply_sql.py backend/tests/test_acceptance_sc.py::TestApplySolvePath -v
```
