//! HTTP router: lab API, health, uploads and the Dioxus static app.

use axum::extract::State;
use axum::http::StatusCode;
use axum::response::{IntoResponse, Json, Redirect};
use axum::routing::{get, post};
use axum::Router;
use serde_json::json;
use tower_http::cors::CorsLayer;
use tower_http::services::{ServeDir, ServeFile};
use tower_http::trace::TraceLayer;

use crate::AppState;

pub mod lab;

pub fn router(state: AppState) -> Router {
    let index = state.config.static_dir.join("index.html");
    let static_ready = index.is_file();

    let api = Router::new()
        .route("/health", get(lab::health))
        .route("/models", get(lab::models))
        .route("/stats", get(lab::stats))
        .route(
            "/captures",
            get(lab::list_captures).post(lab::create_capture),
        )
        .route("/captures/{id}", axum::routing::delete(lab::delete_capture))
        .route("/predict", post(lab::predict))
        .route("/export.csv", get(lab::export_csv));

    let mut app = Router::new()
        .route("/health", get(basic_health))
        .route("/", get(|| async { Redirect::permanent("/lab/") }))
        .nest("/api/lab", api)
        .fallback(not_found)
        .with_state(state.clone());

    if static_ready {
        let service = ServeDir::new(&state.config.static_dir)
            .append_index_html_on_directories(true)
            .fallback(ServeFile::new(index));
        app = app.nest_service("/lab", service);
    } else {
        tracing::warn!(
            dir = %state.config.static_dir.display(),
            "web/dist is missing: /lab/ will return 503 until `trunk build --release` runs"
        );
        app = app
            .route("/lab", get(static_unavailable))
            .route("/lab/", get(static_unavailable))
            .route("/lab/{*rest}", get(static_unavailable));
    }
    app.nest_service(
        "/uploads/lab",
        ServeDir::new(&state.config.upload_dir).append_index_html_on_directories(false),
    )
    .layer(axum::extract::DefaultBodyLimit::max(16 * 1024 * 1024))
    .layer(CorsLayer::permissive())
    .layer(TraceLayer::new_for_http())
}

async fn basic_health(State(state): State<AppState>) -> impl IntoResponse {
    let db_ok = tokio::time::timeout(
        std::time::Duration::from_secs(3),
        crate::db::ping(&state.db),
    )
    .await
    .map(|result| result.is_ok())
    .unwrap_or(false);
    let models = state.registry.snapshot().len();

    Json(json!({
        "status": if db_ok && models > 0 { "ok" } else { "degraded" },
        "service": "agriscan-lab-api",
        "version": env!("CARGO_PKG_VERSION"),
        "db": db_ok,
        "models": models,
        "time": chrono::Utc::now().to_rfc3339_opts(chrono::SecondsFormat::Secs, true),
    }))
}

async fn static_unavailable() -> impl IntoResponse {
    (
        StatusCode::SERVICE_UNAVAILABLE,
        Json(json!({
            "error": "static_unavailable",
            "message": "web/dist chưa được build. Chạy `cd rust_lab/web && trunk build --release`."
        })),
    )
}

async fn not_found() -> impl IntoResponse {
    (
        StatusCode::NOT_FOUND,
        Json(json!({ "error": "not_found", "message": "Không tìm thấy endpoint." })),
    )
}
