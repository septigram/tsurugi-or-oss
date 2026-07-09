-- tsurugi-or 共通テーブル
-- 冪等: CREATE TABLE IF NOT EXISTS（FR-107）

CREATE TABLE IF NOT EXISTS sessions (
  session_id         VARCHAR(64)  NOT NULL PRIMARY KEY,
  title              VARCHAR(256) NOT NULL,
  problem_schema_id  VARCHAR(128),
  created_at         TIMESTAMP WITH TIME ZONE NOT NULL,
  row_version        INTEGER      NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS memos (
  keyword      VARCHAR(256)  NOT NULL PRIMARY KEY,
  body           VARCHAR(10240) NOT NULL,
  updated_at     TIMESTAMP WITH TIME ZONE NOT NULL,
  row_version    INTEGER       NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS optimization_runs (
  run_id           VARCHAR(64)  NOT NULL PRIMARY KEY,
  session_id       VARCHAR(64)  NOT NULL,
  problem_schema   VARCHAR(128) NOT NULL,
  solver           VARCHAR(64)  NOT NULL,
  status           VARCHAR(32)  NOT NULL,
  objective_value  DOUBLE PRECISION,
  solution_type    VARCHAR(32)  NOT NULL,
  solved_at        TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE IF NOT EXISTS solution_rows (
  run_id        VARCHAR(64) NOT NULL,
  row_index     INTEGER     NOT NULL,
  payload_json  VARCHAR(65535) NOT NULL,
  PRIMARY KEY (run_id, row_index)
);

CREATE TABLE IF NOT EXISTS chat_messages (
  message_id      VARCHAR(64)  NOT NULL PRIMARY KEY,
  session_id      VARCHAR(64)  NOT NULL,
  message_role    VARCHAR(16)  NOT NULL,
  content         VARCHAR(65535) NOT NULL,
  metadata_json   VARCHAR(65535),
  created_at      TIMESTAMP WITH TIME ZONE NOT NULL
);
