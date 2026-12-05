//! Shared application data and loaders.
//!
//! Signals are `Copy`, so the whole context can be copied into every async task
//! and event handler without lifetimes.

use dioxus::prelude::*;
use wasm_bindgen_futures::spawn_local;

use crate::api;

#[derive(Clone, Copy)]
pub struct Ctx {
    pub health: Signal<Option<api::Health>>,
    pub health_err: Signal<Option<String>>,

    pub models: Signal<Vec<api::ModelInfo>>,
    pub models_loading: Signal<bool>,
    pub models_err: Signal<Option<String>>,

    pub stats: Signal<Option<api::Stats>>,
    pub stats_err: Signal<Option<String>>,

    pub captures: Signal<Vec<api::Capture>>,
    pub captures_total: Signal<i64>,
    pub captures_loading: Signal<bool>,
    pub captures_err: Signal<Option<String>>,

    pub filter_orchard: Signal<String>,
    pub filter_label: Signal<String>,
}

impl Ctx {
    pub fn refresh_all(self) {
        self.load_health();
        self.load_models();
        self.load_stats();
        self.load_captures();
    }

    /// Refresh after a capture/prediction/delete so overview and dataset agree.
    pub fn refresh_after_write(self) {
        self.load_health();
        self.load_stats();
        self.load_captures();
    }

    pub fn on_tab(self, tab: &str) {
        match tab {
            "overview" => {
                self.load_health();
                self.load_stats();
                self.load_captures();
            }
            "dataset" => {
                self.load_stats();
                self.load_captures();
            }
            "predict" | "compare" | "models" => {
                if self.models.peek().is_empty() && !*self.models_loading.peek() {
                    self.load_models();
                }
            }
            _ => {}
        }
    }

    pub fn set_orchard_filter(mut self, value: String) {
        self.filter_orchard.set(value);
        self.load_captures();
    }

    pub fn set_label_filter(mut self, value: String) {
        self.filter_label.set(value);
        self.load_captures();
    }

    pub fn load_health(self) {
        let mut health = self.health;
        let mut health_err = self.health_err;
        spawn_local(async move {
            match api::get_json::<api::Health>("/health").await {
                Ok(value) => {
                    health.set(Some(value));
                    health_err.set(None);
                }
                Err(message) => health_err.set(Some(message)),
            }
        });
    }

    pub fn load_models(self) {
        let mut models = self.models;
        let mut models_loading = self.models_loading;
        let mut models_err = self.models_err;
        models_loading.set(true);
        spawn_local(async move {
            match api::get_json::<api::ModelsResponse>("/models").await {
                Ok(response) => {
                    models.set(response.models);
                    models_err.set(response.error.filter(|message| !message.trim().is_empty()));
                }
                Err(message) => models_err.set(Some(message)),
            }
            models_loading.set(false);
        });
    }

    pub fn load_stats(self) {
        let mut stats = self.stats;
        let mut stats_err = self.stats_err;
        spawn_local(async move {
            match api::get_json::<api::Stats>("/stats").await {
                Ok(value) => {
                    stats.set(Some(value));
                    stats_err.set(None);
                }
                Err(message) => stats_err.set(Some(message)),
            }
        });
    }

    pub fn load_captures(self) {
        let mut captures = self.captures;
        let mut captures_total = self.captures_total;
        let mut captures_loading = self.captures_loading;
        let mut captures_err = self.captures_err;

        let orchard = self.filter_orchard.read().clone();
        let label = self.filter_label.read().clone();

        let mut path = String::from("/captures?limit=200");
        if !orchard.trim().is_empty() {
            path.push_str("&orchard_id=");
            path.push_str(&api::url_encode(orchard.trim()));
        }
        if !label.trim().is_empty() {
            path.push_str("&label=");
            path.push_str(&api::url_encode(label.trim()));
        }

        captures_loading.set(true);
        spawn_local(async move {
            match api::get_json::<api::CapturesResponse>(&path).await {
                Ok(response) => {
                    captures_total.set(response.total.max(response.captures.len() as i64));
                    captures.set(response.captures);
                    captures_err.set(None);
                }
                Err(message) => captures_err.set(Some(message)),
            }
            captures_loading.set(false);
        });
    }
}
