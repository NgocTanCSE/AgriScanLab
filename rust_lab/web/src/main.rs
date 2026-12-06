mod api;
mod ctx;
mod tabs;
mod ui;

use dioxus::prelude::*;

use ctx::Ctx;

const TABS: [(&str, &str); 6] = [
    ("overview", "Tổng quan"),
    ("capture", "Thu thập"),
    ("predict", "Dự đoán"),
    ("compare", "So sánh"),
    ("dataset", "Dữ liệu"),
    ("models", "Mô hình"),
];

fn main() {
    dioxus::launch(App);
}

#[component]
fn App() -> Element {
    let health = use_signal(|| None::<api::Health>);
    let health_err = use_signal(|| None::<String>);

    let models = use_signal(Vec::<api::ModelInfo>::new);
    let models_loading = use_signal(|| false);
    let models_err = use_signal(|| None::<String>);

    let stats = use_signal(|| None::<api::Stats>);
    let stats_err = use_signal(|| None::<String>);

    let captures = use_signal(Vec::<api::Capture>::new);
    let captures_total = use_signal(|| 0_i64);
    let captures_loading = use_signal(|| false);
    let captures_err = use_signal(|| None::<String>);

    let filter_orchard = use_signal(String::new);
    let filter_label = use_signal(String::new);

    let ctx = use_context_provider(|| Ctx {
        health,
        health_err,
        models,
        models_loading,
        models_err,
        stats,
        stats_err,
        captures,
        captures_total,
        captures_loading,
        captures_err,
        filter_orchard,
        filter_label,
    });

    let tab = use_signal(|| "overview".to_string());

    // Kick off the first load once, after the component mounts.
    use_hook(move || ctx.refresh_all());

    let current_tab = tab();
    let health_snapshot = ctx.health.read().clone();
    let health_error = ctx.health_err.read().clone();

    let (health_class, health_text) = if health_error.is_some() {
        ("health bad", "API lỗi".to_string())
    } else if let Some(value) = health_snapshot.as_ref() {
        let model_ok = value
            .model_service
            .as_ref()
            .map(|service| service.ok)
            .unwrap_or(false);
        if value.status == "ok" && model_ok {
            ("health ok", "Model service OK".to_string())
        } else {
            ("health bad", "Model service lỗi".to_string())
        }
    } else {
        ("health", "Đang kiểm tra…".to_string())
    };

    let banner = health_error
        .as_ref()
        .map(|message| format!("Không gọi được /api/lab/health: {message}"))
        .or_else(|| {
            health_snapshot
                .as_ref()
                .and_then(|value| value.model_service.as_ref())
                .filter(|service| !service.ok)
                .map(|service| {
                    service
                        .error
                        .clone()
                        .filter(|message| !message.trim().is_empty())
                        .unwrap_or_else(|| {
                            "Model service chưa sẵn sàng. Kiểm tra container lab-api / MODEL_DIR."
                                .to_string()
                        })
                })
        });

    let panel: Element = match current_tab.as_str() {
        "capture" => rsx! { tabs::capture::CaptureTab {} },
        "predict" => rsx! { tabs::predict::PredictTab {} },
        "compare" => rsx! { tabs::compare::CompareTab {} },
        "dataset" => rsx! { tabs::dataset::DatasetTab {} },
        "models" => rsx! { tabs::models::ModelsTab {} },
        _ => rsx! { tabs::overview::OverviewTab {} },
    };

    rsx! {
        div { class: "app-shell",
            aside { class: "rail", aria_label: "Lab sections",
                div { class: "rail-logo", aria_hidden: "true", "AL" }
                { TABS.iter().copied().map(|(key, label)| {
                    let class = if current_tab == key { "rail-item active" } else { "rail-item" };
                    rsx! {
                        button {
                            class,
                            r#type: "button",
                            title: "{label}",
                            aria_label: "{label}",
                            onclick: move |_evt: MouseEvent| {
                                ui::set_signal(tab, key.to_string());
                                ctx.on_tab(key);
                            },
                            ui::TabIcon { tab_key: key.to_string() }
                            span { class: "rail-label", "{label}" }
                        }
                    }
                }) }
            }

            div { class: "workspace",
                header { class: "topbar",
                    div { class: "brand",
                        div {
                            h1 { "AgriScan Lab" }
                            p { "Phiên bản thực nghiệm · Rust/WASM · kiểm chứng chéo vườn" }
                        }
                    }
                    div { class: "{health_class}",
                        span { class: "dot" }
                        span { "{health_text}" }
                    }
                }

                main {
                    if let Some(message) = banner.as_ref() {
                        div { class: "banner error", "{message}" }
                    }
                    {panel}
                }

                footer { class: "footer",
                    span { "AgriScan Lab · dữ liệu cục bộ · không thay thế chẩn đoán chuyên gia" }
                    a {
                        href: "/api/lab/health",
                        target: "_blank",
                        rel: "noreferrer",
                        "API health"
                    }
                }
            }
        }
    }
}
