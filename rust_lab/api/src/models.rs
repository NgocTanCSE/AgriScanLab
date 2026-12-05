//! Model JSON loading, hot reload and linear softmax inference.
//!
//! Model files follow `MODEL_SPEC.md`:
//!   classes x (coef x features) + intercept, optional StandardScaler mean/scale.

use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::{Arc, RwLock};
use std::time::UNIX_EPOCH;

use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

use crate::features::{HOG_DIMS, HSV_DIMS};
use crate::labels;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Feature {
    Hsv,
    Hog,
}

impl Feature {
    pub fn dims(self) -> usize {
        match self {
            Feature::Hsv => HSV_DIMS,
            Feature::Hog => HOG_DIMS,
        }
    }

    fn from_names(feature: &str, kind: &str) -> Option<Self> {
        let feature = feature.trim().to_ascii_lowercase();
        if feature.contains("hog") {
            return Some(Feature::Hog);
        }
        if feature.contains("hsv") {
            return Some(Feature::Hsv);
        }
        let kind = kind.to_ascii_lowercase();
        if kind.contains("hog") {
            Some(Feature::Hog)
        } else if kind.contains("hsv") {
            Some(Feature::Hsv)
        } else {
            None
        }
    }
}

#[derive(Debug, Deserialize)]
struct ModelFile {
    #[serde(default)]
    name: String,
    #[serde(default)]
    version: String,
    #[serde(default)]
    kind: String,
    #[serde(default)]
    crop: String,
    #[serde(default)]
    input_size: Option<usize>,
    #[serde(default)]
    feature: String,
    #[serde(default)]
    classes: Vec<String>,
    #[serde(default)]
    display_labels: HashMap<String, String>,
    #[serde(default)]
    scientific_names: HashMap<String, String>,
    #[serde(default)]
    recommendations: HashMap<String, String>,
    #[serde(default)]
    severity: HashMap<String, String>,
    #[serde(default)]
    scaler_mean: Option<Vec<f64>>,
    #[serde(default)]
    scaler_scale: Option<Vec<f64>>,
    #[serde(default)]
    coef: Vec<Vec<f64>>,
    #[serde(default)]
    intercept: Vec<f64>,
    #[serde(default)]
    metrics: Value,
    #[serde(default)]
    trained_at: Option<String>,
}

#[derive(Debug)]
pub struct Model {
    pub name: String,
    pub version: String,
    pub kind: String,
    pub crop: String,
    pub feature: Feature,
    pub input_size: usize,
    pub classes: Vec<String>,
    pub display_labels: HashMap<String, String>,
    pub scientific_names: HashMap<String, String>,
    pub recommendations: HashMap<String, String>,
    pub severity: HashMap<String, String>,
    pub scaler_mean: Option<Vec<f64>>,
    pub scaler_scale: Option<Vec<f64>>,
    pub coef: Vec<Vec<f64>>,
    pub intercept: Vec<f64>,
    pub metrics: Value,
    pub trained_at: Option<String>,
}

#[derive(Debug, Clone, Serialize)]
pub struct ModelSummary {
    pub name: String,
    pub version: String,
    pub kind: String,
    pub crop: String,
    pub classes: Vec<String>,
    pub metrics: Value,
    pub trained_at: Option<String>,
}

impl Model {
    pub fn summary(&self) -> ModelSummary {
        ModelSummary {
            name: self.name.clone(),
            version: self.version.clone(),
            kind: self.kind.clone(),
            crop: self.crop.clone(),
            classes: self.classes.clone(),
            metrics: self.metrics.clone(),
            trained_at: self.trained_at.clone(),
        }
    }

    pub fn display_label(&self, slug: &str) -> String {
        self.display_labels
            .get(slug)
            .cloned()
            .filter(|v| !v.is_empty())
            .unwrap_or_else(|| {
                let fallback = labels::display_label(slug);
                if fallback.is_empty() {
                    slug.to_string()
                } else {
                    fallback.to_string()
                }
            })
    }

    pub fn scientific_name(&self, slug: &str) -> String {
        self.scientific_names
            .get(slug)
            .cloned()
            .unwrap_or_else(|| labels::scientific_name(slug).to_string())
    }

    pub fn recommendation(&self, slug: &str) -> String {
        self.recommendations
            .get(slug)
            .cloned()
            .filter(|v| !v.is_empty())
            .unwrap_or_else(|| labels::recommendation(slug).to_string())
    }

    pub fn severity(&self, slug: &str) -> String {
        self.severity
            .get(slug)
            .cloned()
            .filter(|v| !v.is_empty())
            .unwrap_or_else(|| labels::severity(slug).to_string())
    }

    /// Softmax over `x @ coef.T + intercept`, returned as `(class_index, prob)`
    /// sorted by descending probability. Uses f64 like the Python parity script.
    pub fn predict(&self, features: &[f32]) -> Result<Vec<(usize, f64)>, ModelError> {
        if features.len() != self.feature.dims() {
            return Err(ModelError::FeatureMismatch {
                expected: self.feature.dims(),
                got: features.len(),
            });
        }

        let mut x = Vec::with_capacity(features.len());
        for (i, raw) in features.iter().enumerate() {
            let value = *raw as f64;
            let value = match (&self.scaler_mean, &self.scaler_scale) {
                (Some(mean), Some(scale)) => {
                    let scale = if scale[i] == 0.0 { 1.0 } else { scale[i] };
                    (value - mean[i]) / scale
                }
                (None, Some(scale)) => {
                    let scale = if scale[i] == 0.0 { 1.0 } else { scale[i] };
                    value / scale
                }
                _ => value,
            };
            x.push(value);
        }

        let mut logits = Vec::with_capacity(self.classes.len());
        for (class_index, row) in self.coef.iter().enumerate() {
            let mut logit = self.intercept.get(class_index).copied().unwrap_or(0.0);
            for (weight, value) in row.iter().zip(&x) {
                logit += weight * value;
            }
            logits.push(logit);
        }

        let max = logits.iter().copied().fold(f64::NEG_INFINITY, f64::max);
        let mut sum = 0.0;
        let mut probs: Vec<f64> = logits
            .iter()
            .map(|logit| {
                let value = (logit - max).exp();
                sum += value;
                value
            })
            .collect();
        if sum > 0.0 {
            for prob in &mut probs {
                *prob /= sum;
            }
        }

        let mut order: Vec<usize> = (0..probs.len()).collect();
        order.sort_by(|a, b| {
            probs[*b]
                .partial_cmp(&probs[*a])
                .unwrap_or(std::cmp::Ordering::Equal)
                .then_with(|| a.cmp(b))
        });
        Ok(order
            .into_iter()
            .map(|index| (index, probs[index]))
            .collect())
    }
}

#[derive(Debug, thiserror::Error)]
pub enum ModelError {
    #[error("feature length mismatch: expected {expected}, got {got}")]
    FeatureMismatch { expected: usize, got: usize },
}

fn default_input_size() -> usize {
    128
}

fn load_model_file(path: &Path) -> Result<Model, String> {
    let text = fs::read_to_string(path).map_err(|err| format!("cannot read: {err}"))?;
    let file: ModelFile =
        serde_json::from_str(&text).map_err(|err| format!("invalid JSON: {err}"))?;

    let name = if file.name.trim().is_empty() {
        path.file_stem()
            .and_then(|s| s.to_str())
            .unwrap_or("unknown")
            .to_string()
    } else {
        file.name.trim().to_string()
    };

    if file.classes.is_empty() {
        return Err("`classes` is empty".to_string());
    }
    if file.coef.is_empty() {
        return Err("`coef` is empty".to_string());
    }
    if file.coef.len() != file.classes.len() {
        return Err(format!(
            "`coef` has {} rows but there are {} classes",
            file.coef.len(),
            file.classes.len()
        ));
    }

    let feature = Feature::from_names(&file.feature, &file.kind)
        .ok_or_else(|| "unknown feature/kind (expected hsv or hog)".to_string())?;
    let dims = feature.dims();
    let input_size = file.input_size.unwrap_or_else(default_input_size);
    if input_size != 128 {
        return Err(format!(
            "unsupported input_size {input_size} (expected 128)"
        ));
    }
    for row in &file.coef {
        if row.len() != dims {
            return Err(format!(
                "`coef` row has {} values, expected {dims} for feature {}",
                row.len(),
                file.feature
            ));
        }
    }
    if let Some(scale) = &file.scaler_scale {
        if scale.len() != dims {
            return Err(format!(
                "`scaler_scale` has {} values, expected {dims}",
                scale.len()
            ));
        }
    }
    if let Some(mean) = &file.scaler_mean {
        if mean.len() != dims {
            return Err(format!(
                "`scaler_mean` has {} values, expected {dims}",
                mean.len()
            ));
        }
    }

    let mut intercept = file.intercept;
    if intercept.is_empty() {
        intercept = vec![0.0; file.classes.len()];
    } else if intercept.len() != file.classes.len() {
        return Err(format!(
            "`intercept` has {} values, expected {}",
            intercept.len(),
            file.classes.len()
        ));
    }

    let kind = if file.kind.trim().is_empty() {
        match feature {
            Feature::Hsv => "hsv_logreg".to_string(),
            Feature::Hog => "hog_logreg".to_string(),
        }
    } else {
        file.kind.trim().to_string()
    };
    let crop = if file.crop.trim().is_empty() {
        "rice".to_string()
    } else {
        file.crop.trim().to_ascii_lowercase()
    };
    let metrics = if file.metrics.is_null() {
        json!({})
    } else {
        file.metrics
    };

    Ok(Model {
        name,
        version: file.version,
        kind,
        crop,
        feature,
        input_size,
        classes: file.classes,
        display_labels: file.display_labels,
        scientific_names: file.scientific_names,
        recommendations: file.recommendations,
        severity: file.severity,
        scaler_mean: file.scaler_mean,
        scaler_scale: file.scaler_scale,
        coef: file.coef,
        intercept,
        metrics,
        trained_at: file.trained_at,
    })
}

#[derive(Debug, Clone, PartialEq, Eq)]
struct SignatureEntry {
    file: String,
    len: u64,
    modified_ns: u128,
}

fn directory_signature(dir: &Path) -> Vec<SignatureEntry> {
    let Ok(entries) = fs::read_dir(dir) else {
        return Vec::new();
    };
    let mut signature: Vec<SignatureEntry> = entries
        .filter_map(|entry| entry.ok())
        .filter_map(|entry| {
            let path = entry.path();
            let name = path.file_name()?.to_str()?.to_string();
            if name.starts_with('.') || path.extension().and_then(|e| e.to_str()) != Some("json") {
                return None;
            }
            let meta = entry.metadata().ok()?;
            let modified_ns = meta
                .modified()
                .ok()
                .and_then(|time| time.duration_since(UNIX_EPOCH).ok())
                .map(|duration| duration.as_nanos())
                .unwrap_or(0);
            Some(SignatureEntry {
                file: name,
                len: meta.len(),
                modified_ns,
            })
        })
        .collect();
    signature.sort_by(|a, b| a.file.cmp(&b.file));
    signature
}

fn scan(dir: &Path) -> (Vec<SignatureEntry>, Arc<Vec<Arc<Model>>>, Vec<String>) {
    let signature = directory_signature(dir);
    let mut errors = Vec::new();
    let mut models = Vec::new();

    if !dir.is_dir() {
        errors.push(format!("MODEL_DIR {} không tồn tại", dir.display()));
    }

    for entry in &signature {
        let path = dir.join(&entry.file);
        match load_model_file(&path) {
            Ok(model) => {
                if models.iter().any(|m: &Arc<Model>| m.name == model.name) {
                    errors.push(format!(
                        "{}: duplicate model name `{}`, keeping the first file",
                        entry.file, model.name
                    ));
                    continue;
                }
                models.push(Arc::new(model));
            }
            Err(err) => {
                tracing::warn!(file = %entry.file, error = %err, "skipping model file");
                errors.push(format!("{}: {err}", entry.file));
            }
        }
    }

    models.sort_by(|a, b| a.name.cmp(&b.name));
    (signature, Arc::new(models), errors)
}

struct RegistryState {
    signature: Vec<SignatureEntry>,
    models: Arc<Vec<Arc<Model>>>,
    errors: Vec<String>,
}

/// Directory-backed model registry. Cheaply detects model file additions,
/// replacements and removals on each request and reloads without a restart.
pub struct Registry {
    dir: PathBuf,
    state: RwLock<RegistryState>,
}

impl Registry {
    pub fn load(dir: impl Into<PathBuf>) -> Self {
        let dir = dir.into();
        let (signature, models, errors) = scan(&dir);
        Self {
            dir,
            state: RwLock::new(RegistryState {
                signature,
                models,
                errors,
            }),
        }
    }

    pub fn dir(&self) -> &Path {
        &self.dir
    }

    pub fn snapshot(&self) -> Arc<Vec<Arc<Model>>> {
        let signature = directory_signature(&self.dir);
        if let Ok(state) = self.state.read() {
            if state.signature == signature {
                return state.models.clone();
            }
        }
        self.reload_if_changed(Some(signature))
    }

    pub fn reload(&self) -> Arc<Vec<Arc<Model>>> {
        self.reload_if_changed(None)
    }

    fn reload_if_changed(&self, expected: Option<Vec<SignatureEntry>>) -> Arc<Vec<Arc<Model>>> {
        let mut state = match self.state.write() {
            Ok(state) => state,
            Err(poisoned) => poisoned.into_inner(),
        };
        if let Some(expected) = expected {
            if state.signature == expected {
                return state.models.clone();
            }
        }
        let (signature, models, errors) = scan(&self.dir);
        if !errors.is_empty() {
            for error in &errors {
                tracing::warn!(error = %error, "model registry problem");
            }
        }
        tracing::info!(
            dir = %self.dir.display(),
            models = models.len(),
            "model registry loaded"
        );
        state.signature = signature;
        state.models = models;
        state.errors = errors;
        state.models.clone()
    }

    pub fn error_message(&self) -> Option<String> {
        let Ok(state) = self.state.read() else {
            return Some("Không đọc được model registry.".to_string());
        };
        if state.models.is_empty() {
            if state.errors.is_empty() {
                Some(format!(
                    "Chưa có model trong {}. Chạy research/scripts/export_rust_models.py để xuất model JSON.",
                    self.dir.display()
                ))
            } else {
                Some(format!(
                    "Chưa nạp được model trong {}: {}",
                    self.dir.display(),
                    state.errors.join("; ")
                ))
            }
        } else if state.errors.is_empty() {
            None
        } else {
            Some(state.errors.join("; "))
        }
    }
}

/// Pick the requested model, or a sensible default for the crop. HSV models
/// win ties because they are the demo baseline (`hsv_logreg_rice`).
pub fn select<'a>(
    models: &'a [Arc<Model>],
    name: Option<&str>,
    crop: &str,
) -> Option<&'a Arc<Model>> {
    if let Some(name) = name {
        let name = name.trim();
        if name.is_empty() {
            return select(models, None, crop);
        }
        return models
            .iter()
            .find(|m| m.name == name)
            .or_else(|| models.iter().find(|m| m.name.eq_ignore_ascii_case(name)));
    }

    let mut candidates: Vec<&Arc<Model>> = models
        .iter()
        .filter(|m| !m.crop.is_empty() && m.crop.eq_ignore_ascii_case(crop))
        .collect();
    if candidates.is_empty() {
        candidates = models.iter().collect();
    }
    candidates.sort_by(|a, b| {
        kind_rank(&a.kind)
            .cmp(&kind_rank(&b.kind))
            .then_with(|| a.name.cmp(&b.name))
    });
    candidates.first().copied()
}

fn kind_rank(kind: &str) -> u8 {
    if kind.to_ascii_lowercase().contains("hog") {
        1
    } else {
        0
    }
}
