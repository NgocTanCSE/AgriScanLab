//! `/api/lab/*` handlers.

use std::path::Path;
use std::time::{Duration, Instant};

use axum::body::Bytes;
use axum::extract::{Path as AxumPath, Query, State};
use axum::http::{header, StatusCode};
use axum::response::{IntoResponse, Response};
use axum::Json;
use chrono::{DateTime, NaiveDate, NaiveDateTime, Utc};
use serde::Deserialize;
use serde_json::{json, Value};
use sqlx::postgres::PgRow;
use sqlx::Row;
use uuid::Uuid;

use crate::db;
use crate::error::{AppError, AppResult};
use crate::features::{self, ImageDataError};
use crate::labels;
use crate::models::{self, Model};
use crate::AppState;

const LABELS: [&str; 6] = [
    "bacterial_blight",
    "blast",
    "brown_spot",
    "tungro",
    "healthy",
    "uncertain",
];

const CAPTURE_SELECT: &str = r#"
SELECT c.id, c.image, c.crop, c.orchard_id, c.plant_id, c.leaf_id, c.label,
       c.severity, c.notes, c.gps_lat::float8 AS gps_lat, c.gps_lon::float8 AS gps_lon,
       c.captured_at, c.device, c.annotator, c.label_source, c.split_group, c.created_at,
       p.label AS pred_label, p.confidence::float8 AS pred_confidence,
       p.model_name AS pred_model, p.version AS pred_version,
       p.topk AS pred_topk, p.latency_ms AS pred_latency
FROM lab_captures c
LEFT JOIN LATERAL (
    SELECT label, confidence, model_name, version, topk, latency_ms
    FROM lab_predictions
    WHERE capture_id = c.id
    ORDER BY created_at DESC, id DESC
    LIMIT 1
) p ON TRUE
"#;

const CAPTURE_ORDER: &str = " ORDER BY c.created_at DESC, c.id DESC";
const CAPTURE_FILTER: &str =
    " WHERE ($1::text = '' OR c.orchard_id = $1) AND ($2::text = '' OR c.label = $2)";

#[derive(Debug, Deserialize)]
pub struct ListQuery {
    limit: Option<String>,
    offset: Option<String>,
    orchard_id: Option<String>,
    label: Option<String>,
}

// ---------------------------------------------------------------------------
// Shared helpers
// ---------------------------------------------------------------------------

fn iso_timestamp(value: NaiveDateTime) -> String {
    // TIMESTAMP columns are stored in UTC (the service always converts input
    // offsets); append `Z` so browsers parse the instant correctly.
    format!("{}Z", value.format("%Y-%m-%dT%H:%M:%S"))
}

fn human_timestamp(value: NaiveDateTime) -> String {
    value.format("%Y-%m-%d %H:%M:%S").to_string()
}

fn now_iso() -> String {
    Utc::now().to_rfc3339_opts(chrono::SecondsFormat::Secs, true)
}

fn round1(value: f64) -> f64 {
    (value * 10.0).round() / 10.0
}

fn round4(value: f64) -> f64 {
    (value * 10_000.0).round() / 10_000.0
}

fn new_id(prefix: &str) -> String {
    let hex = Uuid::new_v4().simple().to_string();
    format!("{prefix}{}", &hex[..12])
}

fn parse_json_body(body: &Bytes) -> AppResult<Value> {
    if body.is_empty() {
        return Err(AppError::bad_request(
            "invalid_json",
            "Body JSON trống hoặc không hợp lệ.",
        ));
    }
    let value: Value = serde_json::from_slice(body)
        .map_err(|_| AppError::bad_request("invalid_json", "Body JSON trống hoặc không hợp lệ."))?;
    if !value.is_object() {
        return Err(AppError::bad_request(
            "invalid_json",
            "Body JSON phải là object.",
        ));
    }
    Ok(value)
}

/// Trimmed string value, accepting numbers too (`gps_lat` is often sent as a
/// string by the old form). Missing/null/whitespace become `""`.
fn text_field(body: &Value, key: &str) -> String {
    match body.get(key) {
        Some(Value::String(value)) => value.trim().to_string(),
        Some(Value::Number(value)) => value.to_string(),
        Some(Value::Bool(value)) => value.to_string(),
        _ => String::new(),
    }
}

fn number_field(body: &Value, key: &str) -> Option<f64> {
    match body.get(key) {
        Some(Value::Number(value)) => value.as_f64(),
        Some(Value::String(value)) => {
            let trimmed = value.trim();
            if trimmed.is_empty() {
                None
            } else {
                trimmed.parse::<f64>().ok()
            }
        }
        _ => None,
    }
}

fn clamp_chars(value: &str, max: usize) -> String {
    value.chars().take(max).collect()
}

/// Parse ISO-8601 / common SQL date strings. Invalid or empty input falls back
/// to "now", matching `strtotime($value) ?: date(...)` in the PHP controller.
fn parse_captured_at(body: &Value) -> NaiveDateTime {
    let raw = text_field(body, "captured_at");
    if raw.is_empty() {
        return Utc::now().naive_utc();
    }
    if let Ok(value) = DateTime::parse_from_rfc3339(&raw) {
        return value.with_timezone(&Utc).naive_utc();
    }
    for format in [
        "%Y-%m-%dT%H:%M:%S%.f",
        "%Y-%m-%d %H:%M:%S%.f",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d %H:%M",
    ] {
        if let Ok(value) = NaiveDateTime::parse_from_str(&raw, format) {
            return value;
        }
    }
    if let Ok(date) = NaiveDate::parse_from_str(&raw, "%Y-%m-%d") {
        return date.and_hms_opt(0, 0, 0).unwrap_or_default();
    }
    Utc::now().naive_utc()
}

fn image_error(err: ImageDataError) -> AppError {
    match err {
        ImageDataError::Missing => AppError::bad_request("missing_image", err.to_string()),
        ImageDataError::Invalid => AppError::bad_request("invalid_image", err.to_string()),
        ImageDataError::TooLarge => AppError::payload_too_large("image_too_large", err.to_string()),
    }
}

async fn save_upload(upload_dir: &Path, image: &str) -> AppResult<String> {
    let (bytes, ext) = features::parse_image_payload(image).map_err(image_error)?;
    tokio::fs::create_dir_all(upload_dir).await?;

    let filename = format!("lab_{}.{ext}", &Uuid::new_v4().simple().to_string()[..16]);
    let path = upload_dir.join(&filename);
    if let Err(err) = tokio::fs::write(&path, &bytes).await {
        tracing::error!(path = %path.display(), error = %err, "cannot write upload");
        return Err(AppError::internal("Không lưu được ảnh."));
    }
    Ok(format!("/uploads/lab/{filename}"))
}

async fn remove_upload(upload_dir: &Path, image_url: &str) {
    // Never touch demo images outside uploads/lab.
    if !image_url.contains("/uploads/lab/") {
        return;
    }
    let Some(name) = image_url.rsplit('/').next() else {
        return;
    };
    if name.is_empty() || name == "." || name == ".." || name.contains('\\') {
        return;
    }
    let path = upload_dir.join(name);
    match tokio::fs::remove_file(&path).await {
        Ok(()) => tracing::info!(path = %path.display(), "deleted upload"),
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => {}
        Err(err) => tracing::warn!(path = %path.display(), error = %err, "cannot delete upload"),
    }
}

fn capture_json(row: &PgRow) -> Result<Value, sqlx::Error> {
    let captured_at: NaiveDateTime = row.try_get("captured_at")?;
    let created_at: NaiveDateTime = row.try_get("created_at")?;
    let pred_label: Option<String> = row.try_get("pred_label")?;
    let pred_confidence: Option<f64> = row.try_get("pred_confidence")?;
    let pred_model: Option<String> = row.try_get("pred_model")?;
    let pred_version: Option<String> = row.try_get("pred_version")?;
    let pred_latency: Option<i32> = row.try_get("pred_latency")?;
    let pred_topk: Option<Value> = row.try_get("pred_topk")?;
    let topk = match pred_topk {
        Some(Value::Array(items)) => Value::Array(items),
        _ => json!([]),
    };

    Ok(json!({
        "id": row.try_get::<String, _>("id")?,
        "image": row.try_get::<String, _>("image")?,
        "crop": row.try_get::<String, _>("crop")?,
        "orchard_id": row.try_get::<String, _>("orchard_id")?,
        "plant_id": row.try_get::<String, _>("plant_id")?,
        "leaf_id": row.try_get::<String, _>("leaf_id")?,
        "label": row.try_get::<String, _>("label")?,
        "severity": row.try_get::<String, _>("severity")?,
        "notes": row.try_get::<String, _>("notes")?,
        "gps_lat": row.try_get::<Option<f64>, _>("gps_lat")?,
        "gps_lon": row.try_get::<Option<f64>, _>("gps_lon")?,
        "captured_at": iso_timestamp(captured_at),
        "device": row.try_get::<String, _>("device")?,
        "annotator": row.try_get::<String, _>("annotator")?,
        "label_source": row.try_get::<String, _>("label_source")?,
        "split_group": row.try_get::<String, _>("split_group")?,
        "created_at": iso_timestamp(created_at),
        "prediction": {
            "label": pred_label,
            "confidence": pred_confidence,
            "model_name": pred_model,
            "version": pred_version,
            "topk": topk,
            "latency_ms": pred_latency,
        },
    }))
}

fn timestamp_iso_now() -> String {
    now_iso()
}

// ---------------------------------------------------------------------------
// GET /api/lab/health
// ---------------------------------------------------------------------------

pub async fn health(State(state): State<AppState>) -> impl IntoResponse {
    let models = state.registry.snapshot();
    let (db_ok, captures, orchards) = health_db(&state).await;

    let model_service = if models.is_empty() {
        json!({
            "ok": false,
            "health": Value::Null,
            "error": state.registry.error_message(),
        })
    } else {
        let names: Vec<&str> = models.iter().map(|m| m.name.as_str()).collect();
        json!({
            "ok": true,
            "health": {"status": "ok", "models": names, "count": models.len()},
            "error": Value::Null,
        })
    };

    let status = if db_ok && !models.is_empty() {
        "ok"
    } else {
        "degraded"
    };

    Json(json!({
        "status": status,
        "db": db_ok,
        "captures": captures,
        "orchards": orchards,
        "model_service": model_service,
        "models": models.iter().map(|m| m.summary()).collect::<Vec<_>>(),
        "time": timestamp_iso_now(),
    }))
}

async fn health_db(state: &AppState) -> (bool, i64, i64) {
    let future = async {
        db::ping(&state.db).await.ok()?;
        let captures = sqlx::query_scalar::<_, i64>("SELECT count(*) FROM lab_captures")
            .fetch_one(&state.db)
            .await
            .ok()?;
        let orchards =
            sqlx::query_scalar::<_, i64>("SELECT count(DISTINCT orchard_id) FROM lab_captures")
                .fetch_one(&state.db)
                .await
                .ok()?;
        Some((captures, orchards))
    };
    match tokio::time::timeout(Duration::from_secs(3), future).await {
        Ok(Some((captures, orchards))) => (true, captures, orchards),
        Ok(None) | Err(_) => (false, 0, 0),
    }
}

// ---------------------------------------------------------------------------
// GET /api/lab/models
// ---------------------------------------------------------------------------

pub async fn models(State(state): State<AppState>) -> impl IntoResponse {
    let loaded = state.registry.snapshot();
    Json(json!({
        "models": loaded.iter().map(|m| m.summary()).collect::<Vec<_>>(),
        "error": state.registry.error_message(),
    }))
}

// ---------------------------------------------------------------------------
// GET /api/lab/stats
// ---------------------------------------------------------------------------

pub async fn stats(State(state): State<AppState>) -> AppResult<Json<Value>> {
    let by_orchard = sqlx::query(
        "SELECT orchard_id, count(*) AS n FROM lab_captures
         GROUP BY orchard_id ORDER BY n DESC, orchard_id ASC",
    )
    .fetch_all(&state.db)
    .await?
    .into_iter()
    .map(|row| {
        Ok(json!({
            "orchard_id": row.try_get::<String, _>("orchard_id")?,
            "n": row.try_get::<i64, _>("n")?,
        }))
    })
    .collect::<Result<Vec<_>, sqlx::Error>>()?;

    let by_label = sqlx::query(
        "SELECT label, count(*) AS n FROM lab_captures
         GROUP BY label ORDER BY n DESC, label ASC",
    )
    .fetch_all(&state.db)
    .await?
    .into_iter()
    .map(|row| {
        Ok(json!({
            "label": row.try_get::<String, _>("label")?,
            "n": row.try_get::<i64, _>("n")?,
        }))
    })
    .collect::<Result<Vec<_>, sqlx::Error>>()?;

    let by_prediction = sqlx::query(
        "SELECT model_name, label, count(*) AS n FROM lab_predictions
         GROUP BY model_name, label ORDER BY n DESC, model_name ASC, label ASC",
    )
    .fetch_all(&state.db)
    .await?
    .into_iter()
    .map(|row| {
        Ok(json!({
            "model_name": row.try_get::<String, _>("model_name")?,
            "label": row.try_get::<String, _>("label")?,
            "n": row.try_get::<i64, _>("n")?,
        }))
    })
    .collect::<Result<Vec<_>, sqlx::Error>>()?;

    let agreement_row = sqlx::query(
        "SELECT count(*) AS n,
                coalesce(sum(CASE WHEN p.label = c.label THEN 1 ELSE 0 END), 0) AS correct
         FROM lab_captures c
         JOIN LATERAL (
             SELECT label FROM lab_predictions
             WHERE capture_id = c.id
             ORDER BY created_at DESC, id DESC LIMIT 1
         ) p ON TRUE
         WHERE c.label <> 'uncertain'",
    )
    .fetch_optional(&state.db)
    .await?;

    let (n, correct) = match agreement_row {
        Some(row) => (
            row.try_get::<i64, _>("n")?,
            row.try_get::<i64, _>("correct")?,
        ),
        None => (0, 0),
    };
    let agreement = json!({
        "n": n,
        "correct": correct,
        "accuracy": if n > 0 { json!(round4(correct as f64 / n as f64)) } else { Value::Null },
    });

    Ok(Json(json!({
        "by_orchard": by_orchard,
        "by_label": by_label,
        "by_prediction": by_prediction,
        "agreement": agreement,
    })))
}

// ---------------------------------------------------------------------------
// GET /api/lab/captures
// ---------------------------------------------------------------------------

pub async fn list_captures(
    State(state): State<AppState>,
    Query(query): Query<ListQuery>,
) -> AppResult<Json<Value>> {
    let limit = query
        .limit
        .as_deref()
        .and_then(|v| v.trim().parse::<i64>().ok())
        .unwrap_or(100)
        .clamp(1, 500);
    let offset = query
        .offset
        .as_deref()
        .and_then(|v| v.trim().parse::<i64>().ok())
        .unwrap_or(0)
        .max(0);
    let orchard = query.orchard_id.unwrap_or_default().trim().to_string();
    let label = query.label.unwrap_or_default().trim().to_string();

    let sql = format!("{CAPTURE_SELECT}{CAPTURE_FILTER}{CAPTURE_ORDER} LIMIT $3 OFFSET $4");
    let rows = sqlx::query(sqlx::AssertSqlSafe(sql))
        .bind(&orchard)
        .bind(&label)
        .bind(limit)
        .bind(offset)
        .fetch_all(&state.db)
        .await?;

    let captures = rows
        .iter()
        .map(capture_json)
        .collect::<Result<Vec<_>, sqlx::Error>>()?;

    let total: i64 = sqlx::query_scalar(sqlx::AssertSqlSafe(format!(
        "SELECT count(*) FROM lab_captures c{CAPTURE_FILTER}"
    )))
    .bind(&orchard)
    .bind(&label)
    .fetch_one(&state.db)
    .await?;

    Ok(Json(json!({
        "captures": captures,
        "total": total,
        "limit": limit,
        "offset": offset,
    })))
}

// ---------------------------------------------------------------------------
// POST /api/lab/captures
// ---------------------------------------------------------------------------

pub async fn create_capture(
    State(state): State<AppState>,
    body: Bytes,
) -> AppResult<(StatusCode, Json<Value>)> {
    let body = parse_json_body(&body)?;

    let image = text_field(&body, "image");
    if image.is_empty() {
        return Err(AppError::bad_request("missing_image", "Thiếu dữ liệu ảnh."));
    }

    let label = {
        let value = text_field(&body, "label").to_ascii_lowercase();
        if value.is_empty() {
            "uncertain".to_string()
        } else {
            value
        }
    };
    if !LABELS.contains(&label.as_str()) {
        return Err(AppError::bad_request("invalid_label", "Nhãn không hợp lệ."));
    }

    let crop = {
        let value = text_field(&body, "crop").to_ascii_lowercase();
        if value.is_empty() {
            "rice".to_string()
        } else {
            value
        }
    };
    let orchard = {
        let value = clamp_chars(&text_field(&body, "orchard_id"), 64);
        if value.is_empty() {
            "unknown".to_string()
        } else {
            value
        }
    };
    let plant = clamp_chars(&text_field(&body, "plant_id"), 64);
    let leaf = clamp_chars(&text_field(&body, "leaf_id"), 64);
    let notes = text_field(&body, "notes");
    let severity = {
        let value = clamp_chars(&text_field(&body, "severity").to_ascii_lowercase(), 32);
        if value.is_empty() {
            "unknown".to_string()
        } else {
            value
        }
    };
    let device = clamp_chars(&text_field(&body, "device"), 128);
    let annotator = clamp_chars(&text_field(&body, "annotator"), 64);
    let label_source = {
        let value = clamp_chars(&text_field(&body, "label_source"), 32);
        if value.is_empty() {
            "expert".to_string()
        } else {
            value
        }
    };

    let gps_lat = number_field(&body, "gps_lat").filter(|v| (-90.0..=90.0).contains(v));
    let gps_lon = number_field(&body, "gps_lon").filter(|v| (-180.0..=180.0).contains(v));
    let captured_at = parse_captured_at(&body);

    let image_url = save_upload(&state.config.upload_dir, &image).await?;
    let id = new_id("lab_");
    let split_group = if orchard == "unknown" {
        "unknown".to_string()
    } else {
        orchard.clone()
    };

    sqlx::query(
        "INSERT INTO lab_captures
           (id, image, crop, orchard_id, plant_id, leaf_id, label, severity,
            notes, gps_lat, gps_lon, captured_at, device, annotator,
            label_source, split_group, created_at)
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9,
                 $10::float8::numeric, $11::float8::numeric, $12, $13, $14,
                 $15, $16, NOW())",
    )
    .bind(&id)
    .bind(&image_url)
    .bind(&crop)
    .bind(&orchard)
    .bind(&plant)
    .bind(&leaf)
    .bind(&label)
    .bind(&severity)
    .bind(&notes)
    .bind(gps_lat)
    .bind(gps_lon)
    .bind(captured_at)
    .bind(&device)
    .bind(&annotator)
    .bind(&label_source)
    .bind(&split_group)
    .execute(&state.db)
    .await?;

    let row = sqlx::query(sqlx::AssertSqlSafe(format!(
        "{CAPTURE_SELECT} WHERE c.id = $1"
    )))
    .bind(&id)
    .fetch_one(&state.db)
    .await?;

    Ok((
        StatusCode::CREATED,
        Json(json!({ "ok": true, "capture": capture_json(&row)? })),
    ))
}

// ---------------------------------------------------------------------------
// POST /api/lab/predict
// ---------------------------------------------------------------------------

pub async fn predict(State(state): State<AppState>, body: Bytes) -> AppResult<Json<Value>> {
    let started = Instant::now();
    let body = parse_json_body(&body)?;

    let image = text_field(&body, "image");
    if image.is_empty() {
        return Err(AppError::bad_request("missing_image", "Thiếu dữ liệu ảnh."));
    }
    let requested_crop = {
        let value = text_field(&body, "crop").to_ascii_lowercase();
        if value.is_empty() {
            "rice".to_string()
        } else {
            value
        }
    };
    let requested_model = {
        let value = text_field(&body, "model");
        if value.is_empty() {
            None
        } else {
            Some(value)
        }
    };
    let capture_id = {
        let value = text_field(&body, "capture_id");
        if value.is_empty() {
            None
        } else {
            Some(value)
        }
    };

    let loaded = state.registry.snapshot();
    if loaded.is_empty() {
        return Err(AppError::service_unavailable(
            "model_unavailable",
            state
                .registry
                .error_message()
                .unwrap_or_else(|| "Chưa có model trong MODEL_DIR.".to_string()),
        ));
    }

    let model =
        models::select(&loaded, requested_model.as_deref(), &requested_crop).ok_or_else(|| {
            AppError::not_found(
                "model_not_found",
                format!(
                    "Không tìm thấy model {}.",
                    requested_model.as_deref().unwrap_or("")
                ),
            )
        })?;

    let rgb = features::decode_image_data(&image).map_err(image_error)?;
    let feature_vector = match model.feature {
        models::Feature::Hsv => features::hsv_features(&rgb),
        models::Feature::Hog => features::hog_features(&rgb),
    };
    let scored = model
        .predict(&feature_vector)
        .map_err(|err| AppError::internal(format!("Không tính được dự đoán: {err}")))?;
    let latency_ms = started.elapsed().as_millis().min(i64::MAX as u128) as i64;

    let (best_index, best_prob) = scored[0];
    let best_label = model.classes[best_index].clone();
    let confidence = round1(best_prob * 100.0);

    let mut topk = Vec::with_capacity(4);
    for (index, prob) in scored.iter().take(4) {
        let label = &model.classes[*index];
        topk.push(json!({
            "label": label,
            "display_label": model.display_label(label),
            "score": round1(prob * 100.0),
        }));
    }

    let crop = if model.crop.is_empty() {
        requested_crop
    } else {
        model.crop.clone()
    };
    let prediction = json!({
        "crop": crop,
        "crop_label": labels::crop_label(&crop),
        "disease": best_label,
        "disease_label": model.display_label(&best_label),
        "pathogen": model.scientific_name(&best_label),
        "severity": model.severity(&best_label),
        "confidence": confidence,
        "recommendation": model.recommendation(&best_label),
        "regions": [],
        "topk": topk,
        "model_name": model.name,
        "model_version": model.version,
        "latency_ms": latency_ms,
    });

    if let Some(capture_id) = capture_id {
        if let Err(err) = store_prediction(
            &state.db,
            &capture_id,
            model,
            &best_label,
            confidence,
            &prediction["topk"],
            latency_ms,
        )
        .await
        {
            // The client still gets its prediction; persistence is best-effort
            // exactly like the PHP controller's optional capture_id branch.
            tracing::warn!(capture_id = %capture_id, error = %err, "cannot store prediction");
        }
    }

    Ok(Json(json!({ "ok": true, "prediction": prediction })))
}

async fn store_prediction(
    pool: &sqlx::PgPool,
    capture_id: &str,
    model: &Model,
    label: &str,
    confidence: f64,
    topk: &Value,
    latency_ms: i64,
) -> Result<(), sqlx::Error> {
    let exists: Option<i32> = sqlx::query_scalar("SELECT 1 FROM lab_captures WHERE id = $1")
        .bind(capture_id)
        .fetch_optional(pool)
        .await?;
    if exists.is_none() {
        tracing::info!(capture_id = %capture_id, "capture not found, prediction not stored");
        return Ok(());
    }

    sqlx::query(
        "INSERT INTO lab_predictions
           (id, capture_id, model_name, version, label, confidence, topk, latency_ms, created_at)
         VALUES ($1, $2, $3, $4, $5, $6::float8::numeric, $7::jsonb, $8, NOW())",
    )
    .bind(new_id("pred_"))
    .bind(capture_id)
    .bind(&model.name)
    .bind(&model.version)
    .bind(label)
    .bind(confidence)
    .bind(topk)
    .bind(latency_ms.clamp(0, i32::MAX as i64) as i32)
    .execute(pool)
    .await?;
    Ok(())
}

// ---------------------------------------------------------------------------
// GET /api/lab/export.csv
// ---------------------------------------------------------------------------

pub async fn export_csv(State(state): State<AppState>) -> AppResult<Response> {
    let rows = sqlx::query(sqlx::AssertSqlSafe(format!(
        "{CAPTURE_SELECT}{CAPTURE_ORDER}"
    )))
    .fetch_all(&state.db)
    .await?;

    let mut csv = String::from("\u{feff}");
    csv.push_str(
        "id,orchard_id,plant_id,leaf_id,label,severity,crop,image,captured_at,\
         annotator,label_source,pred_label,pred_confidence,pred_model,pred_version\n",
    );

    for row in &rows {
        let captured_at: NaiveDateTime = row.try_get("captured_at")?;
        let pred_confidence: Option<f64> = row.try_get("pred_confidence")?;
        let pred_label: Option<String> = row.try_get("pred_label")?;
        let pred_model: Option<String> = row.try_get("pred_model")?;
        let pred_version: Option<String> = row.try_get("pred_version")?;

        let fields = [
            row.try_get::<String, _>("id")?,
            row.try_get::<String, _>("orchard_id")?,
            row.try_get::<String, _>("plant_id")?,
            row.try_get::<String, _>("leaf_id")?,
            row.try_get::<String, _>("label")?,
            row.try_get::<String, _>("severity")?,
            row.try_get::<String, _>("crop")?,
            row.try_get::<String, _>("image")?,
            human_timestamp(captured_at),
            row.try_get::<String, _>("annotator")?,
            row.try_get::<String, _>("label_source")?,
            pred_label.unwrap_or_default(),
            pred_confidence
                .map(|value| format!("{value:.2}"))
                .unwrap_or_default(),
            pred_model.unwrap_or_default(),
            pred_version.unwrap_or_default(),
        ];
        csv.push_str(
            &fields
                .iter()
                .map(|field| csv_field(field))
                .collect::<Vec<_>>()
                .join(","),
        );
        csv.push('\n');
    }

    let mut response = csv.into_response();
    let headers = response.headers_mut();
    headers.insert(
        header::CONTENT_TYPE,
        header::HeaderValue::from_static("text/csv; charset=utf-8"),
    );
    headers.insert(
        header::CONTENT_DISPOSITION,
        header::HeaderValue::from_static("attachment; filename=\"agriscan_lab_captures.csv\""),
    );
    Ok(response)
}

/// PHP's `fputcsv` quoting: commas, quotes, control whitespace and leading or
/// trailing spaces force a quoted field; embedded quotes are doubled.
fn csv_field(field: &str) -> String {
    let needs_quotes = field.contains([',', '"', '\n', '\r', '\t'])
        || field.starts_with(' ')
        || field.ends_with(' ');
    if needs_quotes {
        format!("\"{}\"", field.replace('"', "\"\""))
    } else {
        field.to_string()
    }
}

// ---------------------------------------------------------------------------
// DELETE /api/lab/captures/{id}
// ---------------------------------------------------------------------------

pub async fn delete_capture(
    State(state): State<AppState>,
    AxumPath(id): AxumPath<String>,
) -> AppResult<Json<Value>> {
    let image: Option<String> = sqlx::query_scalar("SELECT image FROM lab_captures WHERE id = $1")
        .bind(&id)
        .fetch_optional(&state.db)
        .await?;

    let result = sqlx::query("DELETE FROM lab_captures WHERE id = $1")
        .bind(&id)
        .execute(&state.db)
        .await?;

    if let Some(image) = image {
        remove_upload(&state.config.upload_dir, &image).await;
    }

    Ok(Json(
        json!({ "ok": true, "deleted": result.rows_affected() }),
    ))
}
