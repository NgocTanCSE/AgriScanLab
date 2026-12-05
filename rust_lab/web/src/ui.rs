//! Shared formatting helpers, file picking and small UI components.

use dioxus::prelude::*;
use wasm_bindgen::JsCast;
use wasm_bindgen::JsValue;
use wasm_bindgen_futures::{spawn_local, JsFuture};

/// Expert labels used by the capture form, predict form and dataset filters.
pub const LABELS: [(&str, &str); 6] = [
    ("blast", "Bệnh đạo ôn"),
    ("brown_spot", "Bệnh đốm nâu"),
    ("bacterial_blight", "Bệnh bạc lá"),
    ("tungro", "Bệnh vàng lùn"),
    ("healthy", "Lá khỏe"),
    ("uncertain", "Không chắc chắn"),
];

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum StatusKind {
    Info,
    Ok,
    Err,
}

pub fn status_class(kind: StatusKind) -> &'static str {
    match kind {
        StatusKind::Info => "status",
        StatusKind::Ok => "status ok",
        StatusKind::Err => "status err",
    }
}

/// Human readable Vietnamese label for a model/dataset class code.
pub fn label_text(code: &str) -> String {
    if code.trim().is_empty() {
        return "—".to_string();
    }
    LABELS
        .iter()
        .find(|(value, _)| *value == code)
        .map(|(_, label)| (*label).to_string())
        .unwrap_or_else(|| code.to_string())
}

pub fn display_label(label: &str, display: Option<&str>) -> String {
    display
        .filter(|value| !value.trim().is_empty())
        .map(str::to_string)
        .unwrap_or_else(|| label_text(label))
}

pub fn opt(value: &Option<String>) -> String {
    value
        .as_deref()
        .filter(|inner| !inner.trim().is_empty())
        .unwrap_or("—")
        .to_string()
}

pub fn fmt_date(value: Option<&str>) -> String {
    let Some(raw) = value.filter(|inner| !inner.trim().is_empty()) else {
        return "—".to_string();
    };

    let date = js_sys::Date::new(&JsValue::from_str(raw));
    if date.get_time().is_nan() {
        return raw.to_string();
    }

    date.to_locale_string("vi-VN", &JsValue::UNDEFINED)
        .as_string()
        .filter(|inner| !inner.is_empty())
        .unwrap_or_else(|| raw.to_string())
}

pub fn fmt_opt_date(value: &Option<String>) -> String {
    fmt_date(value.as_deref())
}

pub fn pct(value: f64) -> String {
    format!("{value:.1}%")
}

pub fn now_iso() -> String {
    js_sys::Date::new_0()
        .to_iso_string()
        .as_string()
        .unwrap_or_default()
}

// ── Signals ────────────────────────────────────────────────────────────────

/// Set a signal through an owned handle, so event closures don't need `mut` bindings.
pub fn set_signal<T>(mut signal: Signal<T>, value: T) {
    signal.set(value);
}

/// Read-modify-write helper for struct form state.
pub fn update<T: Clone + 'static>(mut signal: Signal<T>, change: impl FnOnce(&mut T)) {
    let mut value = signal();
    change(&mut value);
    signal.set(value);
}

// ── File picking ───────────────────────────────────────────────────────────

pub struct PickedImage {
    pub data_url: String,
    pub name: String,
}

fn input_element(id: &str) -> Option<web_sys::HtmlInputElement> {
    web_sys::window()?
        .document()?
        .get_element_by_id(id)?
        .dyn_into::<web_sys::HtmlInputElement>()
        .ok()
}

pub fn click_input(id: &str) {
    if let Some(input) = input_element(id) {
        input.click();
    }
}

pub fn clear_input(id: &str) {
    if let Some(input) = input_element(id) {
        input.set_value("");
    }
}

pub fn confirm(message: &str) -> bool {
    web_sys::window()
        .and_then(|window| window.confirm_with_message(message).ok())
        .unwrap_or(false)
}

/// Read `<input type="file">` as a `data:` URL (FileReader).
pub async fn read_input_file(id: &str) -> Result<PickedImage, String> {
    let input = input_element(id).ok_or_else(|| "Không tìm thấy ô chọn ảnh.".to_string())?;
    let files = input.files().ok_or_else(|| "Chưa chọn ảnh.".to_string())?;
    if files.length() == 0 {
        return Err("Chưa chọn ảnh.".to_string());
    }

    let file = files.get(0).ok_or_else(|| "Chưa chọn ảnh.".to_string())?;
    let mime = file.type_();
    if !mime.is_empty() && !mime.starts_with("image/") {
        return Err("File đã chọn không phải ảnh.".to_string());
    }
    if file.size() > 10.0 * 1024.0 * 1024.0 {
        return Err("Ảnh vượt quá 10 MB.".to_string());
    }

    let name = file.name();
    let reader =
        web_sys::FileReader::new().map_err(|_| "Không tạo được FileReader.".to_string())?;

    let promise = js_sys::Promise::new(&mut |resolve, reject| {
        let reader_on_load = reader.clone();
        let reject_on_load = reject.clone();

        let onload = wasm_bindgen::closure::Closure::once_into_js(move |_: web_sys::Event| {
            match reader_on_load.result() {
                Ok(value) => {
                    let _ = resolve.call1(&JsValue::NULL, &value);
                }
                Err(_) => {
                    let _ = reject_on_load.call0(&JsValue::NULL);
                }
            }
        });
        reader.set_onload(Some(onload.unchecked_ref()));

        let onerror = wasm_bindgen::closure::Closure::once_into_js(move |_: web_sys::Event| {
            let _ = reject.call0(&JsValue::NULL);
        });
        reader.set_onerror(Some(onerror.unchecked_ref()));
    });

    reader
        .read_as_data_url(file.as_ref())
        .map_err(|_| "Không đọc được file ảnh.".to_string())?;

    let value = JsFuture::from(promise)
        .await
        .map_err(|_| "Không đọc được file ảnh.".to_string())?;
    let data_url = value
        .as_string()
        .filter(|inner| !inner.is_empty())
        .ok_or_else(|| "File ảnh rỗng.".to_string())?;

    Ok(PickedImage { data_url, name })
}

// ── Image picker ───────────────────────────────────────────────────────────

/// Click-to-pick dropzone with preview, shared by Capture / Predict / Compare.
#[component]
pub fn ImagePicker(
    id: String,
    title: String,
    hint: String,
    image: Signal<String>,
    filename: Signal<String>,
) -> Element {
    let error = use_signal(|| None::<String>);
    let current_image = image();
    let current_name = filename();
    let input_id = id.clone();
    let open_id = id.clone();
    let clear_id = id.clone();
    let change_id = id.clone();

    rsx! {
        div { class: "picker",
            input {
                id: "{input_id}",
                class: "file-hidden",
                r#type: "file",
                accept: "image/*",
                onchange: move |_evt: FormEvent| {
                    let change_id = change_id.clone();
                    spawn_local(async move {
                        match read_input_file(&change_id).await {
                            Ok(picked) => {
                                set_signal(image, picked.data_url);
                                set_signal(filename, picked.name);
                                set_signal(error, None);
                            }
                            Err(message) => set_signal(error, Some(message)),
                        }
                    });
                },
            }

            div {
                class: "dropzone",
                onclick: move |_evt: MouseEvent| click_input(&open_id),

                if current_image.is_empty() {
                    div { class: "dropzone-inner",
                        div { class: "drop-icon", "＋" }
                        p { b { "{title}" } }
                        p { class: "muted", "{hint}" }
                    }
                } else {
                    img { class: "preview", src: "{current_image}", alt: "Ảnh đã chọn" }
                    button {
                        class: "clear-img",
                        r#type: "button",
                        title: "Bỏ ảnh",
                        onclick: move |evt: MouseEvent| {
                            evt.stop_propagation();
                            set_signal(image, String::new());
                            set_signal(filename, String::new());
                            clear_input(&clear_id);
                            set_signal(error, None);
                        },
                        "×"
                    }
                }
            }

            if !current_name.is_empty() {
                p { class: "img-meta", "Đã chọn: {current_name}" }
            }
            if let Some(message) = error() {
                p { class: "status err", "{message}" }
            }
        }
    }
}
