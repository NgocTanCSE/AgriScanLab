//! API client and serde types for the Plan B Rust service.
//!
//! Every request is same-origin under `/api/lab/*` (the Axum service mounts the
//! SPA at `/lab/`), so no CORS handling or absolute host is needed. Field names
//! follow `rust_lab/API_SPEC.md` exactly.

use gloo_net::http::{Request, Response};
use serde::de::DeserializeOwned;
use serde::{Deserialize, Serialize};
use serde_json::Value;

const API_BASE: &str = "/api/lab";

// ── HTTP helpers ────────────────────────────────────────────────────────────

pub async fn get_json<T: DeserializeOwned>(path: &str) -> Result<T, String> {
    let url = format!("{API_BASE}{path}");
    let response = Request::get(&url)
        .send()
        .await
        .map_err(|e| format!("Không gọi được API: {e}"))?;
    parse(response).await
}

pub async fn post_json<B, T>(path: &str, body: &B) -> Result<T, String>
where
    B: Serialize + ?Sized,
    T: DeserializeOwned,
{
    let url = format!("{API_BASE}{path}");
    let request = Request::post(&url)
        .json(body)
        .map_err(|e| format!("Không tạo được request: {e}"))?;
    let response = request
        .send()
        .await
        .map_err(|e| format!("Không gọi được API: {e}"))?;
    parse(response).await
}

pub async fn delete_json<T: DeserializeOwned>(path: &str) -> Result<T, String> {
    let url = format!("{API_BASE}{path}");
    let response = Request::delete(&url)
        .send()
        .await
        .map_err(|e| format!("Không gọi được API: {e}"))?;
    parse(response).await
}

async fn parse<T: DeserializeOwned>(response: Response) -> Result<T, String> {
    let status = response.status();
    let text = response
        .text()
        .await
        .map_err(|e| format!("Không đọc được phản hồi: {e}"))?;

    if !(200..300).contains(&status) {
        return Err(error_message(status, &text));
    }

    serde_json::from_str::<T>(&text).map_err(|e| format!("Phản hồi không khớp contract API: {e}"))
}

fn error_message(status: u16, body: &str) -> String {
    if let Ok(value) = serde_json::from_str::<Value>(body) {
        for key in ["message", "detail", "error"] {
            if let Some(message) = value
                .get(key)
                .and_then(Value::as_str)
                .filter(|s| !s.is_empty())
            {
                return format!("{message} (HTTP {status})");
            }
        }
    }

    let snippet: String = body.chars().take(160).collect();
    if snippet.trim().is_empty() {
        format!("HTTP {status}")
    } else {
        format!("HTTP {status}: {}", snippet.trim())
    }
}

/// Percent-encode a query value or single path segment.
pub fn url_encode(value: &str) -> String {
    js_sys::encode_uri_component(value)
        .as_string()
        .unwrap_or_else(|| value.to_string())
}

// ── Health / models ────────────────────────────────────────────────────────

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct Health {
    pub status: String,
    pub db: bool,
    pub captures: i64,
    pub orchards: i64,
    pub model_service: Option<ModelService>,
    pub models: Vec<ModelInfo>,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct ModelService {
    pub ok: bool,
    pub health: Value,
    pub error: Option<String>,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct ModelInfo {
    pub name: String,
    pub version: String,
    pub kind: String,
    pub crop: String,
    pub classes: Vec<String>,
    pub metrics: Value,
    pub trained_at: Option<String>,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct ModelsResponse {
    pub models: Vec<ModelInfo>,
    pub error: Option<String>,
}

/// `metrics.grouped_80_20.accuracy` / `metrics.random_80_20.accuracy`.
pub fn metric_accuracy(metrics: &Value, key: &str) -> Option<f64> {
    metrics
        .get(key)
        .and_then(|group| group.get("accuracy"))
        .and_then(Value::as_f64)
}

// ── Stats ──────────────────────────────────────────────────────────────────

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct Stats {
    pub by_orchard: Vec<OrchardCount>,
    pub by_label: Vec<LabelCount>,
    pub by_prediction: Vec<PredictionCount>,
    pub agreement: Option<Agreement>,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct OrchardCount {
    pub orchard_id: Option<String>,
    pub n: i64,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct LabelCount {
    pub label: Option<String>,
    pub n: i64,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct PredictionCount {
    pub model_name: Option<String>,
    pub label: Option<String>,
    pub n: i64,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct Agreement {
    pub n: i64,
    pub correct: i64,
    pub accuracy: Option<f64>,
}

// ── Captures ───────────────────────────────────────────────────────────────

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct Capture {
    pub id: String,
    pub image: String,
    pub crop: Option<String>,
    pub orchard_id: Option<String>,
    pub plant_id: Option<String>,
    pub leaf_id: Option<String>,
    pub label: Option<String>,
    pub severity: Option<String>,
    pub notes: Option<String>,
    pub gps_lat: Option<f64>,
    pub gps_lon: Option<f64>,
    pub captured_at: Option<String>,
    pub created_at: Option<String>,
    pub device: Option<String>,
    pub annotator: Option<String>,
    pub label_source: Option<String>,
    pub split_group: Option<String>,
    pub prediction: Option<PredictionBrief>,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct PredictionBrief {
    pub label: Option<String>,
    pub confidence: Option<f64>,
    pub model_name: Option<String>,
    pub version: Option<String>,
    pub topk: Vec<TopK>,
    pub latency_ms: Option<f64>,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct CapturesResponse {
    pub captures: Vec<Capture>,
    pub total: i64,
    pub limit: i64,
    pub offset: i64,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct CaptureResponse {
    pub ok: bool,
    pub capture: Option<Capture>,
}

#[derive(Clone, Debug, Serialize)]
pub struct CaptureRequest {
    pub image: String,
    pub crop: String,
    pub orchard_id: String,
    pub plant_id: String,
    pub leaf_id: String,
    pub label: String,
    pub severity: String,
    pub notes: String,
    pub gps_lat: Option<f64>,
    pub gps_lon: Option<f64>,
    pub captured_at: String,
    pub device: String,
    pub annotator: String,
    pub label_source: String,
}

// ── Predictions ────────────────────────────────────────────────────────────

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct PredictResponse {
    pub ok: bool,
    pub prediction: Option<Prediction>,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct Prediction {
    pub crop: Option<String>,
    pub crop_label: Option<String>,
    pub disease: String,
    pub disease_label: Option<String>,
    pub pathogen: Option<String>,
    pub severity: Option<String>,
    pub confidence: Option<f64>,
    pub recommendation: Option<String>,
    pub regions: Value,
    pub topk: Vec<TopK>,
    pub model_name: Option<String>,
    pub model_version: Option<String>,
    pub latency_ms: Option<f64>,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct TopK {
    pub label: String,
    pub display_label: Option<String>,
    pub score: f64,
}

#[derive(Clone, Debug, Serialize)]
pub struct PredictRequest {
    pub image: String,
    pub crop: String,
    pub model: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub capture_id: Option<String>,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(default)]
pub struct DeleteResponse {
    pub ok: bool,
    pub deleted: i64,
}
