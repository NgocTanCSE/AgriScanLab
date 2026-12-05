//! Tab Dữ liệu — filtered capture table, thumbnails, delete and CSV export.

use dioxus::prelude::*;
use wasm_bindgen_futures::spawn_local;

use crate::api;
use crate::ctx::Ctx;
use crate::ui::{self, StatusKind};

#[component]
pub fn DatasetTab() -> Element {
    let ctx = use_context::<Ctx>();

    let captures = ctx.captures.read().clone();
    let total = (ctx.captures_total)();
    let loading = (ctx.captures_loading)();
    let load_err = ctx.captures_err.read().clone();
    let stats = ctx.stats.read().clone();
    let orchard_filter = (ctx.filter_orchard)();
    let label_filter = (ctx.filter_label)();
    let delete_msg = use_signal(|| None::<(String, StatusKind)>);
    let delete_state = delete_msg();
    let (delete_text, delete_kind) = match delete_state {
        Some((text, kind)) => (text, kind),
        None => (String::new(), StatusKind::Info),
    };

    let orchard_rows = stats
        .as_ref()
        .map(|value| value.by_orchard.clone())
        .unwrap_or_default();
    let orchard_value = if orchard_filter.is_empty() {
        "__all__".to_string()
    } else {
        orchard_filter.clone()
    };
    let label_value = if label_filter.is_empty() {
        "__all__".to_string()
    } else {
        label_filter.clone()
    };

    rsx! {
        section { class: "panel",
            div { class: "section-head",
                div {
                    p { class: "eyebrow", "Bước 4" }
                    h2 { "Dữ liệu đã thu thập" }
                }
                div { class: "actions",
                    a {
                        class: "btn ghost",
                        href: "/api/lab/export.csv",
                        "Xuất CSV"
                    }
                    button {
                        class: "btn ghost",
                        r#type: "button",
                        onclick: move |_| ctx.load_captures(),
                        "Làm mới"
                    }
                }
            }

            article { class: "card",
                div { class: "filters",
                    label { "Vườn"
                        select {
                            class: "input",
                            value: "{orchard_value}",
                            onchange: move |evt: FormEvent| {
                                let value = evt.value();
                                ctx.set_orchard_filter(if value == "__all__" {
                                    String::new()
                                } else {
                                    value
                                });
                            },
                            option { value: "__all__", "Tất cả" }
                            { orchard_rows.iter().map(|row| {
                                let value = row.orchard_id.clone().unwrap_or_default();
                                let label = format!(
                                    "{} ({})",
                                    row.orchard_id.as_deref().unwrap_or("—"),
                                    row.n
                                );
                                rsx! {
                                    option { value: "{value}", "{label}" }
                                }
                            }) }
                        }
                    }
                    label { "Nhãn"
                        select {
                            class: "input",
                            value: "{label_value}",
                            onchange: move |evt: FormEvent| {
                                let value = evt.value();
                                ctx.set_label_filter(if value == "__all__" {
                                    String::new()
                                } else {
                                    value
                                });
                            },
                            option { value: "__all__", "Tất cả" }
                            for (value, label) in ui::LABELS {
                                option { value: "{value}", "{label}" }
                            }
                        }
                    }
                    button {
                        class: "btn ghost",
                        r#type: "button",
                        onclick: move |_| ctx.load_captures(),
                        "Lọc"
                    }
                    span { class: "pill", "{total} mẫu" }
                }

                if !delete_text.is_empty() {
                    p { class: ui::status_class(delete_kind), "{delete_text}" }
                }

                div { class: "table-wrap",
                    table {
                        thead {
                            tr {
                                th { "Ảnh" }
                                th { "Mã" }
                                th { "Vườn" }
                                th { "Cây/Lá" }
                                th { "Nhãn" }
                                th { "Dự đoán" }
                                th { "Conf." }
                                th { "Model" }
                                th { "Thời gian" }
                                th { "" }
                            }
                        }
                        tbody {
                            if let Some(message) = &load_err {
                                tr {
                                    td { colspan: "10", class: "status err",
                                        "Lỗi tải dữ liệu: {message}"
                                    }
                                }
                            } else if loading && captures.is_empty() {
                                tr {
                                    td { colspan: "10", class: "muted", "Đang tải…" }
                                }
                            } else if captures.is_empty() {
                                tr {
                                    td { colspan: "10", class: "muted", "Chưa có dữ liệu." }
                                }
                            } else {
                                { captures.iter().map(|capture| {
                                    let image = capture.image.clone();
                                    let capture_id = capture.id.clone();
                                    let delete_id = capture_id.clone();
                                    let orchard = ui::opt(&capture.orchard_id);
                                    let plant = ui::opt(&capture.plant_id);
                                    let leaf = ui::opt(&capture.leaf_id);
                                    let time = ui::fmt_date(
                                        capture
                                            .captured_at
                                            .as_deref()
                                            .or(capture.created_at.as_deref()),
                                    );
                                    let prediction = capture.prediction.as_ref();
                                    let pred_label = prediction
                                        .and_then(|value| value.label.clone())
                                        .filter(|value| !value.trim().is_empty());
                                    let confidence = prediction
                                        .and_then(|value| value.confidence)
                                        .map(ui::pct)
                                        .unwrap_or_else(|| "—".to_string());
                                    let model_name = prediction
                                        .and_then(|value| value.model_name.clone())
                                        .filter(|value| !value.trim().is_empty())
                                        .unwrap_or_else(|| "—".to_string());
                                    let matches = pred_label.as_deref()
                                        == capture.label.as_deref();

                                    rsx! {
                                        tr { key: "{capture_id}",
                                            td {
                                                if image.is_empty() {
                                                    span { class: "muted", "—" }
                                                } else {
                                                    img {
                                                        src: "{image}",
                                                        alt: "",
                                                        loading: "lazy"
                                                    }
                                                }
                                            }
                                            td { code { "{capture_id}" } }
                                            td { "{orchard}" }
                                            td { "{plant} / {leaf}" }
                                            td {
                                                span { class: "badge",
                                                    { ui::label_text(
                                                        capture.label.as_deref().unwrap_or("")
                                                    ) }
                                                }
                                            }
                                            td {
                                                if let Some(label) = pred_label.as_deref() {
                                                    span {
                                                        class: if matches { "badge ok" } else { "badge bad" },
                                                        { ui::label_text(label) }
                                                    }
                                                } else {
                                                    span { class: "muted", "—" }
                                                }
                                            }
                                            td { "{confidence}" }
                                            td { "{model_name}" }
                                            td { "{time}" }
                                            td {
                                                button {
                                                    class: "btn danger",
                                                    r#type: "button",
                                                    onclick: move |_evt: MouseEvent| {
                                                        if !ui::confirm("Xoá mẫu này?") {
                                                            return;
                                                        }
                                                        let delete_id = delete_id.clone();
                                                        let mut delete_msg = delete_msg;
                                                        delete_msg.set(Some((
                                                            "Đang xoá…".to_string(),
                                                            StatusKind::Info,
                                                        )));
                                                        spawn_local(async move {
                                                            let path = format!(
                                                                "/captures/{}",
                                                                api::url_encode(&delete_id)
                                                            );
                                                            match api::delete_json::<api::DeleteResponse>(&path).await {
                                                                Ok(_) => {
                                                                    delete_msg.set(Some((
                                                                        "Đã xoá mẫu.".to_string(),
                                                                        StatusKind::Ok,
                                                                    )));
                                                                    ctx.refresh_after_write();
                                                                }
                                                                Err(message) => {
                                                                    delete_msg.set(Some((
                                                                        format!("Không xoá được: {message}"),
                                                                        StatusKind::Err,
                                                                    )));
                                                                }
                                                            }
                                                        });
                                                    },
                                                    "Xoá"
                                                }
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
