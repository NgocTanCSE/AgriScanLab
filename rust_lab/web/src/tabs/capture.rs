//! Tab Thu thập — pick an image, fill metadata, POST /api/lab/captures.

use dioxus::prelude::*;
use wasm_bindgen_futures::spawn_local;

use crate::api;
use crate::ctx::Ctx;
use crate::ui::{self, StatusKind};

#[derive(Clone, Debug)]
struct CaptureForm {
    orchard_id: String,
    plant_id: String,
    leaf_id: String,
    label: String,
    severity: String,
    notes: String,
    annotator: String,
    gps_lat: String,
    gps_lon: String,
}

impl Default for CaptureForm {
    fn default() -> Self {
        Self {
            orchard_id: String::new(),
            plant_id: String::new(),
            leaf_id: String::new(),
            label: "blast".to_string(),
            severity: "warning".to_string(),
            notes: String::new(),
            annotator: "expert-01".to_string(),
            gps_lat: String::new(),
            gps_lon: String::new(),
        }
    }
}

fn parse_coord(value: &str) -> Option<f64> {
    let value = value.trim();
    if value.is_empty() {
        None
    } else {
        value.parse::<f64>().ok()
    }
}

#[component]
pub fn CaptureTab() -> Element {
    let ctx = use_context::<Ctx>();

    let image = use_signal(String::new);
    let filename = use_signal(String::new);
    let form = use_signal(CaptureForm::default);
    let busy = use_signal(|| false);
    let status = use_signal(|| (String::new(), StatusKind::Info));

    let form_value = form();
    let (status_text, status_kind) = status();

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
                ("Nhập mã vườn trước khi lưu.".to_string(), StatusKind::Err),
            );
            return;
        }

        let request = api::CaptureRequest {
            image: data_url,
            crop: "rice".to_string(),
            orchard_id: current.orchard_id.trim().to_string(),
            plant_id: current.plant_id.trim().to_string(),
            leaf_id: current.leaf_id.trim().to_string(),
            label: current.label.clone(),
            severity: current.severity.clone(),
            notes: current.notes.trim().to_string(),
            gps_lat: parse_coord(&current.gps_lat),
            gps_lon: parse_coord(&current.gps_lon),
            captured_at: ui::now_iso(),
            device: "browser".to_string(),
            annotator: if current.annotator.trim().is_empty() {
                "lab-web".to_string()
            } else {
                current.annotator.trim().to_string()
            },
            label_source: "expert".to_string(),
        };

        ui::set_signal(busy, true);
        ui::set_signal(status, ("Đang lưu mẫu…".to_string(), StatusKind::Info));

        spawn_local(async move {
            match api::post_json::<api::CaptureRequest, api::CaptureResponse>("/captures", &request)
                .await
            {
                Ok(response) => {
                    let id = response
                        .capture
                        .map(|capture| capture.id)
                        .unwrap_or_else(|| "?".to_string());
                    ui::set_signal(status, (format!("Đã lưu {id}"), StatusKind::Ok));
                    ui::set_signal(form, CaptureForm::default());
                    ui::set_signal(image, String::new());
                    ui::set_signal(filename, String::new());
                    ui::clear_input("capture-file");
                    ctx.refresh_all();
                }
                Err(message) => {
                    ui::set_signal(status, (format!("Lỗi: {message}"), StatusKind::Err))
                }
            }
            ui::set_signal(busy, false);
        });
    };

    rsx! {
        section { class: "panel",
            div { class: "section-head",
                div {
                    p { class: "eyebrow", "Bước 1" }
                    h2 { "Thu thập mẫu lá" }
                }
                p { class: "muted", "Ảnh + metadata vườn là đơn vị chia train/test." }
            }

            div { class: "grid-2",
                article { class: "card",
                    ui::ImagePicker {
                        id: "capture-file",
                        title: "Chọn ảnh lá",
                        hint: "JPG/PNG, tối đa 10 MB",
                        image: image,
                        filename: filename,
                    }
                }

                article { class: "card",
                    form { class: "form", onsubmit: submit,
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
                            label { span { "Nhãn chuyên gia " span { class: "req", "*" } }
                                select {
                                    class: "input",
                                    name: "label",
                                    value: "{form_value.label}",
                                    onchange: move |evt: FormEvent| {
                                        let value = evt.value();
                                        ui::update(form, |state| state.label = value);
                                    },
                                    for (value, label) in ui::LABELS {
                                        option { value: "{value}", "{label}" }
                                    }
                                }
                            }
                        }

                        div { class: "row",
                            label { "Mức độ"
                                select {
                                    class: "input",
                                    name: "severity",
                                    value: "{form_value.severity}",
                                    onchange: move |evt: FormEvent| {
                                        let value = evt.value();
                                        ui::update(form, |state| state.severity = value);
                                    },
                                    option { value: "warning", "warning" }
                                    option { value: "danger", "danger" }
                                    option { value: "healthy", "healthy" }
                                    option { value: "unknown", "unknown" }
                                }
                            }
                            label { "Người gán nhãn"
                                input {
                                    class: "input",
                                    name: "annotator",
                                    placeholder: "VD: expert-01",
                                    value: "{form_value.annotator}",
                                    oninput: move |evt: FormEvent| {
                                        let value = evt.value();
                                        ui::update(form, |state| state.annotator = value);
                                    },
                                }
                            }
                        }

                        div { class: "row",
                            label { "Vĩ độ (tuỳ chọn)"
                                input {
                                    class: "input",
                                    name: "gps_lat",
                                    r#type: "number",
                                    step: "0.000001",
                                    placeholder: "10.95",
                                    value: "{form_value.gps_lat}",
                                    oninput: move |evt: FormEvent| {
                                        let value = evt.value();
                                        ui::update(form, |state| state.gps_lat = value);
                                    },
                                }
                            }
                            label { "Kinh độ (tuỳ chọn)"
                                input {
                                    class: "input",
                                    name: "gps_lon",
                                    r#type: "number",
                                    step: "0.000001",
                                    placeholder: "106.82",
                                    value: "{form_value.gps_lon}",
                                    oninput: move |evt: FormEvent| {
                                        let value = evt.value();
                                        ui::update(form, |state| state.gps_lon = value);
                                    },
                                }
                            }
                        }

                        label { "Ghi chú"
                            textarea {
                                class: "input",
                                name: "notes",
                                rows: 2,
                                placeholder: "Điều kiện ánh sáng, khoảng cách chụp, triệu chứng…",
                                value: "{form_value.notes}",
                                oninput: move |evt: FormEvent| {
                                    let value = evt.value();
                                    ui::update(form, |state| state.notes = value);
                                },
                            }
                        }

                        div { class: "actions",
                            button { class: "btn primary", r#type: "submit", disabled: busy(),
                                if busy() { "Đang lưu…" } else { "Lưu mẫu" }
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
