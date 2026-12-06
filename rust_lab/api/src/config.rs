//! Runtime configuration, read from environment variables.
//!
//! The service is lab-only: it never talks to Cloudflare and never loads a
//! Python runtime. Everything it needs is a PostgreSQL connection, a directory
//! of model JSON files, an upload directory and a static web build.

use std::env;
use std::path::PathBuf;

use anyhow::{Context, Result};
use sqlx::postgres::PgConnectOptions;

/// Default DB port. The lab compose stack publishes PostgreSQL on 15433
/// (`docker-compose.lab.yml`), which keeps `cargo run` useful out of the box.
const DEFAULT_DB_PORT: u16 = 15433;

#[derive(Debug, Clone)]
pub struct Config {
    /// Full `postgres://...` URL. Wins over the DB_* variables when set.
    pub database_url: Option<String>,
    pub db_host: String,
    pub db_port: u16,
    pub db_name: String,
    pub db_user: String,
    pub db_pass: String,
    /// HTTP port the Axum listener binds to.
    pub port: u16,
    /// Directory served at `/lab/` (must contain `index.html`).
    pub static_dir: PathBuf,
    /// Directory scanned for `*.json` model files.
    pub model_dir: PathBuf,
    /// Directory served at `/uploads/lab/` and written on capture upload.
    pub upload_dir: PathBuf,
}

fn env_str(key: &str) -> Option<String> {
    env::var(key)
        .ok()
        .map(|v| v.trim().to_string())
        .filter(|v| !v.is_empty())
}

fn env_port(key: &str, default: u16) -> u16 {
    env_str(key)
        .and_then(|v| v.parse::<u16>().ok())
        .filter(|v| *v > 0)
        .unwrap_or(default)
}

impl Config {
    pub fn from_env() -> Self {
        Self {
            database_url: env_str("DATABASE_URL"),
            db_host: env_str("DB_HOST").unwrap_or_else(|| "localhost".into()),
            db_port: env_port("DB_PORT", DEFAULT_DB_PORT),
            db_name: env_str("DB_NAME").unwrap_or_else(|| "agriscan_lab".into()),
            db_user: env_str("DB_USER").unwrap_or_else(|| "postgres".into()),
            db_pass: env_str("DB_PASS").unwrap_or_else(|| "postgres".into()),
            port: env_port("PORT", 8890),
            static_dir: PathBuf::from(env_str("STATIC_DIR").unwrap_or_else(|| "web/dist".into())),
            model_dir: PathBuf::from(env_str("MODEL_DIR").unwrap_or_else(|| "models".into())),
            upload_dir: PathBuf::from(
                env_str("UPLOAD_DIR").unwrap_or_else(|| "uploads/lab".into()),
            ),
        }
    }

    /// Build SQLx connect options. Uses `DATABASE_URL` when present, otherwise
    /// assembles them from DB_HOST/DB_PORT/DB_NAME/DB_USER/DB_PASS.
    pub fn connect_options(&self) -> Result<PgConnectOptions> {
        if let Some(url) = &self.database_url {
            return url
                .parse::<PgConnectOptions>()
                .with_context(|| format!("invalid DATABASE_URL ({})", redact_url(url)));
        }

        Ok(PgConnectOptions::new()
            .host(&self.db_host)
            .port(self.db_port)
            .database(&self.db_name)
            .username(&self.db_user)
            .password(&self.db_pass))
    }

    /// Human-readable target for startup logs (never prints the password).
    pub fn db_description(&self) -> String {
        match &self.database_url {
            Some(url) => redact_url(url),
            None => format!(
                "postgres://{}@{}:{}/{}",
                self.db_user, self.db_host, self.db_port, self.db_name
            ),
        }
    }
}

fn redact_url(url: &str) -> String {
    // postgres://user:pass@host/db -> postgres://user:***@host/db
    let Some(scheme_end) = url.find("://") else {
        return url.to_string();
    };
    let rest = &url[scheme_end + 3..];
    let Some(at) = rest.find('@') else {
        return url.to_string();
    };
    let credentials = &rest[..at];
    let Some(colon) = credentials.find(':') else {
        return url.to_string();
    };
    format!(
        "{}://{}:***@{}",
        &url[..scheme_end],
        &credentials[..colon],
        &rest[at + 1..]
    )
}
