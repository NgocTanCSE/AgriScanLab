-- AgriScan Lab — schema for topic 15.
-- Loaded by PostgreSQL on a fresh lab volume (docker-entrypoint-initdb.d).
-- The same tables are created idempotently at runtime by
-- api/services/schema.php::ensureLabSchema().

CREATE TABLE IF NOT EXISTS lab_captures (
  id            VARCHAR(32) PRIMARY KEY,
  image         VARCHAR(255) NOT NULL DEFAULT '',
  crop          VARCHAR(32)  NOT NULL DEFAULT 'rice',
  orchard_id    VARCHAR(64)  NOT NULL DEFAULT 'unknown',
  plant_id      VARCHAR(64)  NOT NULL DEFAULT '',
  leaf_id       VARCHAR(64)  NOT NULL DEFAULT '',
  label         VARCHAR(64)  NOT NULL DEFAULT 'uncertain',
  severity      VARCHAR(32)  NOT NULL DEFAULT 'unknown',
  notes         TEXT         NOT NULL DEFAULT '',
  gps_lat       NUMERIC(9,6) NULL,
  gps_lon       NUMERIC(9,6) NULL,
  captured_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  device        VARCHAR(128) NOT NULL DEFAULT '',
  annotator     VARCHAR(64)  NOT NULL DEFAULT '',
  label_source  VARCHAR(32)  NOT NULL DEFAULT 'expert',
  split_group   VARCHAR(64)  NOT NULL DEFAULT 'unknown',
  created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_lab_captures_orchard
  ON lab_captures (orchard_id, label);
CREATE INDEX IF NOT EXISTS idx_lab_captures_created
  ON lab_captures (created_at DESC);

CREATE TABLE IF NOT EXISTS lab_models (
  name       VARCHAR(64) PRIMARY KEY,
  version    VARCHAR(32) NOT NULL DEFAULT '',
  kind       VARCHAR(32) NOT NULL DEFAULT '',
  metrics    JSONB,
  config     JSONB,
  created_at TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS lab_predictions (
  id         VARCHAR(32) PRIMARY KEY,
  capture_id VARCHAR(32) NULL REFERENCES lab_captures(id) ON DELETE CASCADE,
  model_name VARCHAR(64) NOT NULL DEFAULT '',
  version    VARCHAR(32) NOT NULL DEFAULT '',
  label      VARCHAR(64) NOT NULL DEFAULT '',
  confidence NUMERIC(5,2) NOT NULL DEFAULT 0,
  topk       JSONB,
  latency_ms INTEGER NOT NULL DEFAULT 0,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_lab_predictions_capture
  ON lab_predictions (capture_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_lab_predictions_model
  ON lab_predictions (model_name, created_at DESC);
