//! Tab So sánh — run every model on the same image, highlight highest confidence.

use dioxus::prelude::*;
use wasm_bindgen_futures::spawn_local;

use crate::api;
use crate::ctx::Ctx;
use crate::ui::{self, StatusKind};

#[derive(Clone, Debug)]
struct CompareRow {
    model: String,
    version: String,
    disease: Option<String>,
    disease_label: Option<String>,
    confidence: Option<f64>,
    latency_ms: Option<f64>,
    error: Option<String>,
}

#[component]
pub fn CompareTab() -> Element {
    let ctx = use_context::<Ctx>();

    let image = use_signal(String::new);
    let filename = use_signal(String::new);
    let busy = use_signal(|| false);
    let status = use_signal(|| (String::new(), StatusKind::Info));
    let rows = use_signal(Vec::<CompareRow>::new);

    let models = ctx.models.read().clone();
    let models_err = ctx.models_err.read().clone();
    let models_loading = (ctx.models_loading)();
    let (status_text, status_kind) = status();
    let row_values = rows();

    let mut best_idx: Option<usize> = None;
    for (index, row) in row_values.iter().enumerate() {
        if row.error.is_some() {
            continue;
        }
        let confidence = row.confidence.unwrap_or(0.0);
        let should_replace = match best_idx {
            None => true,
            Some(current) => confidence > row_values[current].confidence.unwrap_or(0.0),
        };
        if should_replace {
            best_idx = Some(index);
        }
    }

    let selected_for_run = models.clone();
    let run = move |_evt: MouseEvent| {
        let data_url = image();
        if data_url.is_empty() {
            ui::set_signal(status, ("Chọn ảnh trước.".to_string(), StatusKind::Err));
            return;
        }
        if selected_for_run.is_empty() {
            ui::set_signal(
                status,
                ("Chưa có model để so sánh.".to_string(), StatusKind::Err),
            );
            return;
        }

        let total = selected_for_run.len();
        let models_for_run = selected_for_run.clone();
        ui::set_signal(busy, true);
        ui::set_signal(rows, Vec::new());
        ui::set_signal(status, ("Đang chạy…".to_string(), StatusKind::Info));

        spawn_local(async move {
            let mut collected: Vec<CompareRow> = Vec::new();

            for (index, entry) in models_for_run.iter().enumerate() {
                ui::set_signal(
                    status,
                    (
                        format!("Đang chạy {}/{}: {}", index + 1, total, entry.name),
                        StatusKind::Info,
                    ),
                );

                let request = api::PredictRequest {
                    image: data_url.clone(),
                    crop: "rice".to_string(),
                    model: entry.name.clone(),
                    capture_id: None,
                };

                let row = match api::post_json::<api::PredictRequest, api::PredictResponse>(
                    "/predict", &request,
                )
                .await
                {
                    Ok(response) => match response.prediction {
                        Some(prediction) => CompareRow {
                            model: entry.name.clone(),
                            version: entry.version.clone(),
                            disease: Some(prediction.disease),
                            disease_label: prediction.disease_label,
                            confidence: prediction.confidence,
                            latency_ms: prediction.latency_ms,
                            error: None,
                        },
                        None => CompareRow {
                            model: entry.name.clone(),
                            version: entry.version.clone(),
                            disease: None,
                            disease_label: None,
                            confidence: None,
                            latency_ms: None,
                            error: Some("Phản hồi thiếu prediction.".to_string()),
                        },
                    },
                    Err(message) => CompareRow {
                        model: entry.name.clone(),
                        version: entry.version.clone(),
                        disease: None,
                        disease_label: None,
                        confidence: None,
                        latency_ms: None,
                        error: Some(message),
                    },
                };

                collected.push(row);
                ui::set_signal(rows, collected.clone());
            }

            ui::set_signal(status, ("Xong.".to_string(), StatusKind::Ok));
            ui::set_signal(busy, false);
        });
    };

    rsx! {
        section { class: "panel",
            div { class: "section-head",
                div {
                    p { class: "eyebrow", "Bước 3" }
                    h2 { "So sánh model trên cùng ảnh" }
                }
                p { class: "muted", "Cùng một ảnh, chạy tất cả model đang có." }
            }

            div { class: "grid-2",
                article { class: "card",
                    ui::ImagePicker {
                        id: "compare-file",
                        title: "Chọn ảnh để so sánh",
                        hint: "Không lưu vào dataset",
                        image: image,
                        filename: filename,
                    }

                    div { class: "actions actions-spaced",
                        button {
                            class: "btn primary",
                            r#type: "button",
                            disabled: busy() || models.is_empty(),
                            onclick: run,
                            if busy() { "Đang chạy…" } else { "Chạy so sánh" }
                        }
                        if !status_text.is_empty() {
                            span { class: ui::status_class(status_kind), "{status_text}" }
                        }
                    }

                    if models_loading && models.is_empty() {
                        p { class: "muted", "Đang tải danh sách model…" }
                    }
                    if let Some(message) = &models_err {
                        p { class: "status err", "Không tải được model: {message}" }
                    }
                }

                article { class: "card",
                    div { class: "card-head", h3 { "Kết quả" } }

                    if row_values.is_empty() {
                        p { class: "muted", "Chưa chạy." }
                    } else {
                        div { class: "table-wrap",
                            table { class: "compare-table",
                                thead {
                                    tr {
                                        th { "Model" }
                                        th { "Top-1" }
                                        th { "Confidence" }
                                        th { "Latency" }
                                    }
                                }
                                tbody {
                                    { row_values.iter().enumerate().map(|(index, row)| {
                                        let is_best = best_idx == Some(index);
                                        let row_class = if is_best { "win" } else { "" };
                                        if let Some(message) = &row.error {
                                            rsx! {
                                                tr { class: row_class,
                                                    td {
                                                        b { "{row.model}" }
                                                        br {}
                                                        span { class: "muted", "v{row.version}" }
                                                    }
                                                    td { colspan: "3", class: "muted", "{message}" }
                                                }
                                            }
                                        } else {
                                            let top1 = ui::display_label(
                                                row.disease.as_deref().unwrap_or(""),
                                                row.disease_label.as_deref(),
                                            );
                                            let confidence = row
                                                .confidence
                                                .map(ui::pct)
                                                .unwrap_or_else(|| "—".to_string());
                                            let latency = row
                                                .latency_ms
                                                .map(|value| format!("{value:.0} ms"))
                                                .unwrap_or_else(|| "—".to_string());
                                            rsx! {
                                                tr { class: row_class,
                                                    td {
                                                        b { "{row.model}" }
                                                        if is_best {
                                                            span { class: "badge ok best-badge", "tốt nhất" }
                                                        }
                                                        br {}
                                                        span { class: "muted", "v{row.version}" }
                                                    }
                                                    td { "{top1}" }
                                                    td { "{confidence}" }
                                                    td { "{latency}" }
                                                }
                                            }
                                        }
                                    }) }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
