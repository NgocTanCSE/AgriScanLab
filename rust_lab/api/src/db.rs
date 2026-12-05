//! PostgreSQL pool + idempotent lab schema bootstrap.
//!
//! The Rust service must work even when the Docker init scripts did not run
//! (for example when pointed at an existing `agriscan_lab` database), so the
//! startup path re-creates the three lab tables and their indexes.

use std::time::Duration;

use sqlx::postgres::{PgPool, PgPoolOptions};

use crate::config::Config;

/// Statements mirror `db/lab_schema.sql`. Kept as separate statements because
/// the extended query protocol does not allow multi-statement batches.
const SCHEMA_STATEMENTS: &[&str] = &[
    r#"CREATE TABLE IF NOT EXISTS lab_captures (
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
    )"#,
    "CREATE INDEX IF NOT EXISTS idx_lab_captures_orchard
        ON lab_captures (orchard_id, label)",
    "CREATE INDEX IF NOT EXISTS idx_lab_captures_created
        ON lab_captures (created_at DESC)",
    r#"CREATE TABLE IF NOT EXISTS lab_models (
        name       VARCHAR(64) PRIMARY KEY,
        version    VARCHAR(32) NOT NULL DEFAULT '',
        kind       VARCHAR(32) NOT NULL DEFAULT '',
        metrics    JSONB,
        config     JSONB,
        created_at TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
    )"#,
    r#"CREATE TABLE IF NOT EXISTS lab_predictions (
        id         VARCHAR(32) PRIMARY KEY,
        capture_id VARCHAR(32) NULL REFERENCES lab_captures(id) ON DELETE CASCADE,
        model_name VARCHAR(64) NOT NULL DEFAULT '',
        version    VARCHAR(32) NOT NULL DEFAULT '',
        label      VARCHAR(64) NOT NULL DEFAULT '',
        confidence NUMERIC(5,2) NOT NULL DEFAULT 0,
        topk       JSONB,
        latency_ms INTEGER NOT NULL DEFAULT 0,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )"#,
    "CREATE INDEX IF NOT EXISTS idx_lab_predictions_capture
        ON lab_predictions (capture_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_lab_predictions_model
        ON lab_predictions (model_name, created_at DESC)",
];

/// Create a lazy pool. No connection is opened here, which lets the HTTP
/// server start (and serve `/health`, `/api/lab/models`, static assets) even
/// when PostgreSQL is temporarily down.
pub fn pool(config: &Config) -> anyhow::Result<PgPool> {
    let options = config.connect_options()?;
    Ok(PgPoolOptions::new()
        .max_connections(8)
        .min_connections(0)
        .acquire_timeout(Duration::from_secs(5))
        .connect_lazy_with(options))
}

/// `SELECT 1` round-trip. Used by `/health`; the caller wraps it in a timeout.
pub async fn ping(pool: &PgPool) -> Result<(), sqlx::Error> {
    sqlx::query_scalar::<_, i32>("SELECT 1")
        .fetch_one(pool)
        .await?;
    Ok(())
}

pub async fn ensure_schema(pool: &PgPool) -> Result<(), sqlx::Error> {
    for statement in SCHEMA_STATEMENTS {
        sqlx::query(*statement).execute(pool).await?;
    }
    Ok(())
}
