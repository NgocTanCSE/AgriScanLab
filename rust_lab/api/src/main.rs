//! AgriScan Lab Plan B — one Rust service replacing the PHP lab API and the
//! Python model service.
//!
//!   /api/lab/*      JSON API (captures, stats, CSV export, predictions)
//!   /lab/*          Dioxus/WASM app (web/dist)
//!   /uploads/lab/*  uploaded leaf images
//!   /health         liveness/readiness summary

mod config;
mod db;
mod error;
mod features;
mod labels;
mod models;
mod routes;

use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use anyhow::Context;
use tracing_subscriber::EnvFilter;

use crate::config::Config;
use crate::models::Registry;

#[derive(Clone)]
pub struct AppState {
    pub config: Arc<Config>,
    pub db: sqlx::PgPool,
    pub registry: Arc<Registry>,
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    if std::env::args().nth(1).as_deref() == Some("dump-features") {
        dump_features()?;
        return Ok(());
    }

    dotenvy::dotenv().ok();
    init_tracing();

    let config = Config::from_env();
    tracing::info!(
        port = config.port,
        db = %config.db_description(),
        static_dir = %config.static_dir.display(),
        model_dir = %config.model_dir.display(),
        upload_dir = %config.upload_dir.display(),
        "starting agriscan-lab-api"
    );

    if let Err(err) = tokio::fs::create_dir_all(&config.upload_dir).await {
        tracing::warn!(
            dir = %config.upload_dir.display(),
            error = %err,
            "cannot create upload directory"
        );
    }

    let pool = db::pool(&config).context("building PostgreSQL pool")?;
    match tokio::time::timeout(Duration::from_secs(10), db::ensure_schema(&pool)).await {
        Ok(Ok(())) => tracing::info!("lab schema ready"),
        Ok(Err(err)) => tracing::warn!(error = %err, "cannot ensure lab schema yet"),
        Err(_) => tracing::warn!("timed out ensuring lab schema"),
    }

    let registry = Arc::new(Registry::load(&config.model_dir));
    match registry.error_message() {
        Some(message) => tracing::warn!(%message, "model registry not ready"),
        None => tracing::info!(models = registry.snapshot().len(), "models loaded"),
    }

    let state = AppState {
        config: Arc::new(config),
        db: pool,
        registry,
    };

    let app = routes::router(state.clone());
    let address = format!("0.0.0.0:{}", state.config.port);
    let listener = tokio::net::TcpListener::bind(&address)
        .await
        .with_context(|| format!("binding {address}"))?;
    tracing::info!("listening on http://{address}");

    axum::serve(listener, app)
        .with_graceful_shutdown(shutdown_signal())
        .await
        .context("serving HTTP")?;
    Ok(())
}

fn init_tracing() {
    let filter = EnvFilter::try_from_default_env()
        .unwrap_or_else(|_| EnvFilter::new("info,tower_http=info,sqlx=warn,agriscan_lab_api=info"));
    tracing_subscriber::fmt()
        .with_env_filter(filter)
        .with_target(true)
        .compact()
        .init();
}

async fn shutdown_signal() {
    let ctrl_c = async {
        let _ = tokio::signal::ctrl_c().await;
    };

    #[cfg(unix)]
    let terminate = async {
        match tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate()) {
            Ok(mut signal) => {
                signal.recv().await;
            }
            Err(_) => std::future::pending::<()>().await,
        }
    };
    #[cfg(not(unix))]
    let terminate = std::future::pending::<()>();

    tokio::select! {
        _ = ctrl_c => {},
        _ = terminate => {},
    }
    tracing::info!("shutdown signal received");
}

/// Debug helper used by the feature-parity tests:
///
///   agriscan-lab-api dump-features hsv --image leaf.jpg
///   agriscan-lab-api dump-features hog --raw leaf.rgb --width 128 --height 128
///
/// Prints one JSON array of f32 feature values on stdout.
fn dump_features() -> anyhow::Result<()> {
    let args: Vec<String> = std::env::args().skip(2).collect();
    let mut feature = "hsv".to_string();
    let mut image: Option<PathBuf> = None;
    let mut raw: Option<PathBuf> = None;
    let mut width: Option<usize> = None;
    let mut height: Option<usize> = None;
    let mut resized_out: Option<PathBuf> = None;

    let mut index = 0;
    while index < args.len() {
        let key = args[index].as_str();
        let value = args
            .get(index + 1)
            .ok_or_else(|| anyhow::anyhow!("missing value for {key}"))?;
        match key {
            "--feature" => feature = value.to_ascii_lowercase(),
            "--image" => image = Some(PathBuf::from(value)),
            "--raw" => raw = Some(PathBuf::from(value)),
            "--width" => width = Some(value.parse()?),
            "--height" => height = Some(value.parse()?),
            "--resized-out" => resized_out = Some(PathBuf::from(value)),
            other => anyhow::bail!("unknown argument {other}"),
        }
        index += 2;
    }

    let rgb = if let Some(path) = raw {
        let data = std::fs::read(&path)?;
        let width = width.ok_or_else(|| anyhow::anyhow!("--width is required with --raw"))?;
        let height = height.ok_or_else(|| anyhow::anyhow!("--height is required with --raw"))?;
        features::Rgb::from_raw(width, height, data)
            .map_err(|err| anyhow::anyhow!(err.to_string()))?
    } else if let Some(path) = image {
        let data = std::fs::read(&path)?;
        features::decode_image_bytes(&data).map_err(|err| anyhow::anyhow!(err.to_string()))?
    } else {
        anyhow::bail!("provide --image PATH or --raw PATH --width W --height H");
    };

    let values = match feature.as_str() {
        "hsv" => features::hsv_features(&rgb),
        "hog" => features::hog_features(&rgb),
        other => anyhow::bail!("unknown feature {other} (expected hsv or hog)"),
    };
    if let Some(path) = resized_out {
        let resized = features::resize_area(&rgb, features::HSV_SIZE);
        std::fs::write(path, &resized.data)?;
    }
    println!("{}", serde_json::to_string(&values)?);
    Ok(())
}
