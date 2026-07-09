#!/usr/bin/env bash
set -euo pipefail

OUTPUT_DIR="${PLUGIN_OUTPUT_DIR:-/out}"
GRPC_ENDPOINT="${UDTF_GRPC_ENDPOINT:-dns:///udtf:50051}"
PROTO_FILES=(
  "/work/udtf/proto/solve.proto"
  "/work/udtf/proto/verify_solvers.proto"
)
TSURUGI_UDF_PROTO="/opt/tsurugi-udf/proto"

echo "=== plugin-builder ==="
echo "tsurugi-udf version: ${TSURUGI_UDF_VERSION:-unknown}"
echo "output dir: ${OUTPUT_DIR}"
echo "grpc endpoint: ${GRPC_ENDPOINT}"

mkdir -p "${OUTPUT_DIR}"

for PROTO_FILE in "${PROTO_FILES[@]}"; do
  echo "proto: ${PROTO_FILE}"
  udf-plugin-builder \
    -I /work/udtf/proto \
    -I "${TSURUGI_UDF_PROTO}" \
    --proto "${PROTO_FILE}" \
    --grpc-endpoint "${GRPC_ENDPOINT}" \
    --output-dir "${OUTPUT_DIR}"
done

echo "=== generated files ==="
find "${OUTPUT_DIR}" -maxdepth 2 -type f | sort
