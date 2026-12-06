//! Tab Mô hình — model registry cards with grouped/random accuracy.

use dioxus::prelude::*;

use crate::api;
use crate::ctx::Ctx;
use crate::ui;

#[component]
pub fn ModelsTab() -> Element {
    let ctx = use_context::<Ctx>();

    let models = ctx.models.read().clone();
    let loading = (ctx.models_loading)();
    let load_err = ctx.models_err.read().clone();

    rsx! {
        section { class: "panel",
            div { class: "section-head",
                div {
                    p { class: "eyebrow", "Model registry" }
                    h2 { "Mô hình đang phục vụ" }
                }
                button {
                    class: "btn ghost",
                    r#type: "button",
                    onclick: move |_| ctx.load_models(),
                    "Làm mới"
                }
            }

            p { class: "muted note",
                "HSV thường đạt accuracy rất cao nhưng dễ học màu/nền; HOG thấp hơn nhưng ít phụ thuộc màu hơn. Dùng cả hai để đối chiếu, đừng chọn model chỉ vì accuracy cao."
            }

            if let Some(message) = &load_err {
                p { class: "status err", "Không tải được model: {message}" }
            }

            if loading && models.is_empty() {
                p { class: "muted", "Đang tải model…" }
            } else if models.is_empty() {
                p { class: "empty-state",
                    "Chưa có model trong MODEL_DIR. Chạy train_classical.py rồi rebuild lab-api."
                }
            } else {
                div { class: "model-grid",
                    { models.iter().map(|entry| {
                        let grouped = api::metric_accuracy(&entry.metrics, "grouped_80_20")
                            .map(|value| format!("{:.2}%", value * 100.0))
                            .unwrap_or_else(|| "—".to_string());
                        let random = api::metric_accuracy(&entry.metrics, "random_80_20")
                            .map(|value| format!("{:.2}%", value * 100.0))
                            .unwrap_or_else(|| "—".to_string());
                        let classes = entry
                            .classes
                            .iter()
                            .map(|class| ui::label_text(class))
                            .collect::<Vec<_>>()
                            .join(" · ");
                        let trained = ui::fmt_opt_date(&entry.trained_at);

                        rsx! {
                            article { class: "card model-card", key: "{entry.name}",
                                div { class: "card-head",
                                    h3 { "{entry.name}" }
                                    span { class: "pill", "v{entry.version}" }
                                }
                                p { class: "model-meta",
                                    "{entry.kind} · crop {entry.crop} · {entry.classes.len()} lớp"
                                }
                                div { class: "metric-row",
                                    span { "Grouped accuracy" }
                                    b { "{grouped}" }
                                }
                                div { class: "metric-row",
                                    span { "Random accuracy" }
                                    b { "{random}" }
                                }
                                div { class: "metric-row",
                                    span { "Train lúc" }
                                    span { "{trained}" }
                                }
                                p { class: "model-meta model-classes",
                                    if classes.is_empty() { "—" } else { "{classes}" }
                                }
                            }
                        }
                    }) }
                }
            }
        }
    }
}
