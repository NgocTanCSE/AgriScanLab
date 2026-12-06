//! Tab Tổng quan — health, counts, label distribution and recent captures.

use dioxus::prelude::*;

use crate::ctx::Ctx;
use crate::ui;

#[component]
pub fn OverviewTab() -> Element {
    let ctx = use_context::<Ctx>();

    let health = ctx.health.read().clone();
    let health_err = ctx.health_err.read().clone();
    let stats = ctx.stats.read().clone();
    let stats_err = ctx.stats_err.read().clone();
    let models = ctx.models.read().clone();
    let captures = ctx.captures.read().clone();
    let captures_err = ctx.captures_err.read().clone();
    let captures_loading = (ctx.captures_loading)();
    let captures_total = (ctx.captures_total)();

    let captures_count = health
        .as_ref()
        .map(|value| value.captures)
        .unwrap_or(captures_total);
    let orchards_count = health
        .as_ref()
        .map(|value| value.orchards)
        .unwrap_or_else(|| {
            stats
                .as_ref()
                .map(|value| value.by_orchard.len() as i64)
                .unwrap_or(0)
        });
    let model_count = health
        .as_ref()
        .map(|value| value.models.len())
        .unwrap_or(models.len());
    let model_ok = health
        .as_ref()
        .and_then(|value| value.model_service.as_ref())
        .map(|service| service.ok)
        .unwrap_or(false);
    let model_status = match &health {
        None => "—".to_string(),
        Some(value) if value.status == "ok" && model_ok => "OK".to_string(),
        Some(_) => "Degraded".to_string(),
    };
    let db_hint = health
        .as_ref()
        .map(|value| format!("db: {}", if value.db { "ok" } else { "lỗi" }))
        .unwrap_or_else(|| "db: —".to_string());

    let label_rows = stats
        .as_ref()
        .map(|value| value.by_label.clone())
        .unwrap_or_default();
    let total_labels: i64 = label_rows.iter().map(|row| row.n).sum();
    let max_label = label_rows.iter().map(|row| row.n).max().unwrap_or(0).max(1);
    let agreement_text = match stats.as_ref().and_then(|value| value.agreement.as_ref()) {
        Some(agreement) if agreement.n > 0 && agreement.accuracy.is_some() => format!(
            "Đồng thuận {}/{} ({:.1}%)",
            agreement.correct,
            agreement.n,
            agreement.accuracy.unwrap_or(0.0) * 100.0
        ),
        _ if total_labels > 0 => format!("{total_labels} ảnh"),
        _ => "—".to_string(),
    };
    let recent: Vec<_> = captures.iter().take(6).cloned().collect();

    rsx! {
        section { class: "panel",
            div { class: "section-head",
                div {
                    p { class: "eyebrow", "Bảng điều khiển" }
                    h2 { "Trạng thái thực nghiệm" }
                }
                button {
                    class: "btn ghost",
                    r#type: "button",
                    onclick: move |_| ctx.refresh_all(),
                    "Làm mới"
                }
            }

            div { class: "cards",
                article { class: "card stat",
                    p { class: "stat-label", "Ảnh đã thu thập" }
                    p { class: "stat-value", "{captures_count}" }
                    p { class: "stat-hint", "lab_captures" }
                }
                article { class: "card stat",
                    p { class: "stat-label", "Số vườn / nhóm chụp" }
                    p { class: "stat-value", "{orchards_count}" }
                    p { class: "stat-hint", "orchard_id" }
                }
                article { class: "card stat",
                    p { class: "stat-label", "Model sẵn sàng" }
                    p { class: "stat-value", "{model_count}" }
                    p { class: "stat-hint", "model service" }
                }
                article { class: "card stat",
                    p { class: "stat-label", "Trạng thái model" }
                    p { class: "stat-value small", "{model_status}" }
                    p { class: "stat-hint", "{db_hint}" }
                }
            }

            if let Some(message) = &health_err {
                p { class: "status err", "Không gọi được /api/lab/health: {message}" }
            }

            div { class: "grid-2",
                article { class: "card",
                    div { class: "card-head",
                        h3 { "Quy trình gợi ý" }
                        span { class: "pill", "5 bước" }
                    }
                    ol { class: "steps",
                        li { b { "Thu thập" } " ảnh lá kèm mã vườn, mã cây, mã lá, nhãn chuyên gia." }
                        li { b { "Dự đoán" } " bằng model đã train; lưu top-k và confidence." }
                        li { b { "So sánh" } " nhiều model trên cùng ảnh." }
                        li { b { "Xuất CSV" } " để tính accuracy trong vườn / ngoài vườn." }
                        li { b { "Phân tích" } " background-only, Grad-CAM, domain gap trong research/." }
                    }
                }

                article { class: "card",
                    div { class: "card-head",
                        h3 { "Phân bố nhãn" }
                        span { class: "pill", "{agreement_text}" }
                    }
                    div { class: "bars",
                        if let Some(message) = &stats_err {
                            p { class: "status err", "Lỗi stats: {message}" }
                        } else if stats.is_none() {
                            p { class: "muted", "Đang tải…" }
                        } else if label_rows.is_empty() {
                            p { class: "muted", "Chưa có dữ liệu." }
                        } else {
                            { label_rows.iter().map(|row| {
                                let count = row.n.max(0);
                                let width = format!(
                                    "width:{:.1}%",
                                    (count as f64 / max_label as f64) * 100.0
                                );
                                let text = ui::label_text(row.label.as_deref().unwrap_or(""));
                                rsx! {
                                    div { class: "bar-row",
                                        span { "{text}" }
                                        div { class: "bar-track",
                                            div { class: "bar-fill", style: "{width}" }
                                        }
                                        b { "{count}" }
                                    }
                                }
                            }) }
                        }
                    }
                }
            }

            article { class: "card",
                div { class: "card-head",
                    h3 { "Ảnh mới nhất" }
                    button {
                        class: "btn ghost",
                        r#type: "button",
                        onclick: move |_| ctx.load_captures(),
                        "Làm mới"
                    }
                }
                div { class: "recent",
                    if let Some(message) = &captures_err {
                        p { class: "status err", "Lỗi tải ảnh: {message}" }
                    } else if captures_loading && recent.is_empty() {
                        p { class: "muted", "Đang tải…" }
                    } else if recent.is_empty() {
                        p { class: "muted", "Chưa có ảnh." }
                    } else {
                        { recent.iter().map(|capture| {
                            let image = capture.image.clone();
                            let meta = format!(
                                "{} · {}",
                                ui::opt(&capture.orchard_id),
                                ui::label_text(capture.label.as_deref().unwrap_or(""))
                            );
                            rsx! {
                                div { class: "recent-item", key: "{capture.id}",
                                    if !image.is_empty() {
                                        img { src: "{image}", alt: "", loading: "lazy" }
                                    }
                                    p { "{meta}" }
                                }
                            }
                        }) }
                    }
                }
            }
        }
    }
}
