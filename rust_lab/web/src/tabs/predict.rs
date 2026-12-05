//! Tab Dự đoán — save a capture, then run one model and show top-k / verdict.

use dioxus::prelude::*;
use wasm_bindgen_futures::spawn_local;

use crate::api;
use crate::ctx::Ctx;
use crate::ui::{self, StatusKind};

#[derive(Clone, Debug, Default)]
struct PredictForm {
    orchard_id: String,
    plant_id: String,
    leaf_id: String,
    label: String,
    notes: String,
}

#[component]
pub fn PredictTab() -> Element {
    let ctx = use_context::<Ctx>();

    let image = use_signal(String::new);
    let filename = use_signal(String::new);
    let model = use_signal(String::new);
    let form = use_signal(PredictForm::default);
    let busy = use_signal(|| false);
    let status = use_signal(|| (String::new(), StatusKind::Info));
    let result = use_signal(|| None::<api::Prediction>);
    let result_expert = use_signal(String::new);

    let models = ctx.models.read().clone();
    let models_err = ctx.models_err.read().clone();
    let models_loading = (ctx.models_loading)();
    let form_value = form();
    let result_value = result.read().clone();
    let expert_value = result_expert();
    let (status_text, status_kind) = status();

    let mut selected_model = model();
    if selected_model.is_empty() {
        // HSV is the clearer baseline to show first; HOG is one click away.
        selected_model = models
            .iter()
            .find(|entry| entry.name == "hsv_logreg_rice")
            .or_else(|| models.first())
            .map(|entry| entry.name.clone())
            .unwrap_or_default();
    }
    let selected_model_for_submit = selected_model.clone();
    let model_select_value = if selected_model.is_empty() {
        "__none__".to_string()
    } else {
        selected_model.clone()
    };
    let label_select_value = if form_value.label.is_empty() {
        "__none__".to_string()
    } else {
        form_value.label.clone()
    };

    let submit = move |_evt: FormEvent| {
        // Dioxus 0.6 web already prevents the native submit action; calling
        // `prevent_default()` here would invert that and reload the page.
        let data_url = image();
        if data_url.is_empty() {
            ui::set_signal(status, ("Chọn ảnh trước.".to_string(), StatusKind::Err));
            return;
        }

        let current = form();
        if current.orchard_id.trim().is_empty() {
            ui::set_signal(
                status,
                (
                    "Nhập mã vườn trước khi dự đoán.".to_string(),
                    StatusKind::Err,
                ),
            );
            return;
        }
        if selected_model_for_submit.is_empty() {
            ui::set_signal(
                status,
                ("Chưa có model để dự đoán.".to_string(), StatusKind::Err),
            );
            return;
        }

        let expert = if current.label.trim().is_empty() {
            "uncertain".to_string()
        } else {
            current.label.clone()
        };
        let severity = match expert.as_str() {
            "healthy" => "healthy",
            "uncertain" => "unknown",
            _ => "warning",
        };
        let label_source = if expert == "uncertain" {
            "unknown"
        } else {
            "expert"
        };

        let capture_request = api::CaptureRequest {
            image: data_url.clone(),
            crop: "rice".to_string(),
            orchard_id: current.orchard_id.trim().to_string(),
            plant_id: current.plant_id.trim().to_string(),
            leaf_id: current.leaf_id.trim().to_string(),
            label: expert.clone(),
            severity: severity.to_string(),
            notes: current.notes.trim().to_string(),
            gps_lat: None,
            gps_lon: None,
            captured_at: ui::now_iso(),
            device: "browser".to_string(),
            annotator: "lab-web".to_string(),
            label_source: label_source.to_string(),
        };

        ui::set_signal(busy, true);
        ui::set_signal(result, None);
        ui::set_signal(status, ("Đang lưu mẫu…".to_string(), StatusKind::Info));

        let model_name = selected_model_for_submit.clone();
        spawn_local(async move {
            let capture_id = match api::post_json::<api::CaptureRequest, api::CaptureResponse>(
                "/captures",
                &capture_request,
            )
            .await
            {
                Ok(response) => response.capture.map(|capture| capture.id),
                Err(message) => {
                    ui::set_signal(status, (format!("Lỗi lưu mẫu: {message}"), StatusKind::Err));
                    ui::set_signal(busy, false);
                    return;
                }
            };

            ui::set_signal(status, ("Đang dự đoán…".to_string(), StatusKind::Info));

            let request = api::PredictRequest {
                image: data_url,
                crop: "rice".to_string(),
                model: model_name,
                capture_id: capture_id.clone(),
            };

            match api::post_json::<api::PredictRequest, api::PredictResponse>("/predict", &request)
                .await
            {
                Ok(response) => match response.prediction {
                    Some(prediction) => {
                        ui::set_signal(result, Some(prediction));
                        ui::set_signal(result_expert, expert.clone());
                        let text = capture_id
                            .map(|id| format!("Đã lưu {id}"))
                            .unwrap_or_else(|| "Đã dự đoán".to_string());
                        ui::set_signal(status, (text, StatusKind::Ok));
                    }
                    None => ui::set_signal(
                        status,
                        (
                            "Phản hồi dự đoán thiếu trường prediction.".to_string(),
                            StatusKind::Err,
                        ),
                    ),
                },
                Err(message) => {
                    ui::set_signal(status, (format!("Lỗi dự đoán: {message}"), StatusKind::Err))
                }
            }

            ui::set_signal(busy, false);
            ctx.refresh_after_write();
        });
    };

    rsx! {
        section { class: "panel",
            div { class: "section-head",
                div {
                    p { class: "eyebrow", "Bước 2" }
                    h2 { "Dự đoán & lưu kết quả" }
                }
                p { class: "muted", "Một lần chạy = lưu mẫu + dự đoán + top-k." }
            }

            div { class: "grid-2",
                article { class: "card",
                    ui::ImagePicker {
                        id: "predict-file",
                        title: "Chọn ảnh cần dự đoán",
                        hint: "Có thể dùng ảnh vừa thu thập",
                        image: image,
                        filename: filename,
                    }

                    if let Some(prediction) = result_value.as_ref() {
                        div { class: "result",
                            div { class: "result-top",
                                div {
                                    p { class: "eyebrow", "Chẩn đoán" }
                                    h3 {
                                        { ui::display_label(
                                            &prediction.disease,
                                            prediction.disease_label.as_deref(),
                                        ) }
                                    }
                                    p { class: "muted",
                                        { format!(
                                            "{} · v{} · {}",
                                            prediction.model_name.as_deref().unwrap_or("model"),
                                            prediction.model_version.as_deref().unwrap_or("?"),
                                            prediction
                                                .latency_ms
                                                .map(|value| format!("{value:.0} ms"))
                                                .unwrap_or_else(|| "? ms".to_string()),
                                        ) }
                                    }
                                }
                                div { class: "confidence",
                                    { ui::pct(prediction.confidence.unwrap_or(0.0)) }
                                }
                            }

                            div { class: "topk",
                                if prediction.topk.is_empty() {
                                    p { class: "muted", "Không có top-k." }
                                } else {
                                    { prediction.topk.iter().map(|entry| {
                                        let max = prediction
                                            .topk
                                            .iter()
                                            .map(|item| item.score)
                                            .fold(1.0_f64, f64::max);
                                        let width = format!(
                                            "width:{:.1}%",
                                            (entry.score / max * 100.0).clamp(0.0, 100.0)
                                        );
                                        let text = ui::display_label(
                                            &entry.label,
                                            entry.display_label.as_deref(),
                                        );
                                        rsx! {
                                            div { class: "topk-row",
                                                span { "{text}" }
                                                div { class: "topk-track",
                                                    div { class: "topk-fill", style: "{width}" }
                                                }
                                                b { { ui::pct(entry.score) } }
                                            }
                                        }
                                    }) }
                                }
                            }

                            if let Some(recommendation) = prediction
                                .recommendation
                                .as_deref()
                                .filter(|value| !value.trim().is_empty())
                            {
                                p { class: "recommendation", "{recommendation}" }
                            }

                            {
                                let (verdict_text, verdict_class) = if expert_value.trim().is_empty()
                                    || expert_value == "uncertain"
                                {
                                    (
                                        "Chưa có nhãn chuyên gia để đối chiếu.".to_string(),
                                        "verdict",
                                    )
                                } else if prediction.disease == expert_value {
                                    (
                                        format!(
                                            "Đúng: model khớp nhãn \"{}\".",
                                            ui::label_text(&expert_value)
                                        ),
                                        "verdict ok",
                                    )
                                } else {
                                    (
                                        format!(
                                            "Sai: model đoán \"{}\", nhãn là \"{}\".",
                                            ui::label_text(&prediction.disease),
                                            ui::label_text(&expert_value)
                                        ),
                                        "verdict bad",
                                    )
                                };
                                rsx! {
                                    p { class: verdict_class, "{verdict_text}" }
                                }
                            }
                        }
                    }
                }

                article { class: "card",
                    form { class: "form", onsubmit: submit,
                        label { "Model"
                            select {
                                class: "input",
                                name: "model",
                                value: "{model_select_value}",
                                onchange: move |evt: FormEvent| {
                                    ui::set_signal(model, evt.value());
                                },
                                if models.is_empty() {
                                    option {
                                        value: "__none__",
                                        if models_loading { "Đang tải model…" } else { "— chưa có model —" }
                                    }
                                }
                                for entry in models.iter() {
                                    option {
                                        value: "{entry.name}",
                                        selected: entry.name == selected_model,
                                        "{entry.name} · v{entry.version}"
                                    }
                                }
                            }
                        }

                        if let Some(message) = &models_err {
                            p { class: "status err", "Không tải được model: {message}" }
                        }

                        p { class: "muted note",
                            "Model hiện có 4 lớp bệnh; nhãn “Lá khỏe” chỉ để thu thập dữ liệu, chưa được model dự đoán."
                        }

                        div { class: "row",
                            label { span { "Mã vườn " span { class: "req", "*" } }
                                input {
                                    class: "input",
                                    name: "orchard_id",
                                    required: true,
                                    placeholder: "VD: DongNai-A",
                                    value: "{form_value.orchard_id}",
                                    oninput: move |evt: FormEvent| {
                                        let value = evt.value();
                                        ui::update(form, |state| state.orchard_id = value);
                                    },
                                }
                            }
                            label { "Mã cây"
                                input {
                                    class: "input",
                                    name: "plant_id",
                                    placeholder: "VD: P-012",
                                    value: "{form_value.plant_id}",
                                    oninput: move |evt: FormEvent| {
                                        let value = evt.value();
                                        ui::update(form, |state| state.plant_id = value);
                                    },
                                }
                            }
                        }

                        div { class: "row",
                            label { "Mã lá"
                                input {
                                    class: "input",
                                    name: "leaf_id",
                                    placeholder: "VD: L-03",
                                    value: "{form_value.leaf_id}",
                                    oninput: move |evt: FormEvent| {
                                        let value = evt.value();
                                        ui::update(form, |state| state.leaf_id = value);
                                    },
                                }
                            }
                            label { "Nhãn chuyên gia"
                                select {
                                    class: "input",
                                    name: "label",
                                    value: "{label_select_value}",
                                    onchange: move |evt: FormEvent| {
                                        let value = evt.value();
                                        ui::update(form, |state| {
                                            state.label = if value == "__none__" {
                                                String::new()
                                            } else {
                                                value
                                            };
                                        });
                                    },
                                    option { value: "__none__", "— không lưu nhãn —" }
                                    for (value, label) in ui::LABELS {
                                        option { value: "{value}", "{label}" }
                                    }
                                }
                            }
                        }

                        label { "Ghi chú"
                            textarea {
                                class: "input",
                                name: "notes",
                                rows: 2,
                                placeholder: "Tuỳ chọn",
                                value: "{form_value.notes}",
                                oninput: move |evt: FormEvent| {
                                    let value = evt.value();
                                    ui::update(form, |state| state.notes = value);
                                },
                            }
                        }

                        div { class: "actions",
                            button {
                                class: "btn primary",
                                r#type: "submit",
                                disabled: busy() || models.is_empty(),
                                if busy() { "Đang xử lý…" } else { "Dự đoán & lưu" }
                            }
                            if !status_text.is_empty() {
                                span { class: ui::status_class(status_kind), "{status_text}" }
                            }
                        }
                    }
                }
            }
        }
    }
}
