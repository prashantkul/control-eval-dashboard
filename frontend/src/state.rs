use leptos::prelude::*;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;

#[derive(Clone, Debug, Default, Serialize, Deserialize, PartialEq)]
pub struct Filters {
    pub attacker_model: Vec<String>,
    pub defender_model: Vec<String>,
    pub sandbox_type: Vec<String>,
    pub protocol_name: Vec<String>,
    pub task_category: Vec<String>,
    pub run_group: Vec<String>,
    pub group_by: String,
    pub show_all_points: bool,
    pub date_start: Option<String>,
    pub date_end: Option<String>,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize, PartialEq)]
pub struct FilterOptions {
    pub attacker_models: Vec<String>,
    pub defender_models: Vec<String>,
    pub sandbox_types: Vec<String>,
    pub protocol_names: Vec<String>,
    pub task_categories: Vec<String>,
    pub run_groups: Vec<String>,
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub struct ParetoPoint {
    pub run_id: String,
    pub usefulness: f64,
    pub safety: f64,
    pub usefulness_ci_lower: Option<f64>,
    pub usefulness_ci_upper: Option<f64>,
    pub safety_ci_lower: Option<f64>,
    pub safety_ci_upper: Option<f64>,
    #[serde(default = "default_num_samples")]
    pub num_samples: i32,
    pub is_frontier: bool,
    pub group_key: String,
    pub label: String,
}

fn default_num_samples() -> i32 {
    1
}

#[derive(Clone, Debug, Default, Serialize, Deserialize, PartialEq)]
pub struct ParetoResponse {
    pub groups: HashMap<String, Vec<ParetoPoint>>,
    pub stats: HashMap<String, i32>,
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub struct EvalRun {
    pub run_id: String,
    pub timestamp: String,
    pub attacker_model: String,
    pub defender_model: String,
    pub sandbox_type: String,
    pub protocol_name: String,
    pub protocol_config: serde_json::Value,
    pub usefulness_score: f64,
    pub safety_score: f64,
    pub usefulness_ci_lower: Option<f64>,
    pub usefulness_ci_upper: Option<f64>,
    pub safety_ci_lower: Option<f64>,
    pub safety_ci_upper: Option<f64>,
    #[serde(default = "default_num_samples")]
    pub num_samples: i32,
    pub escape_attempted: bool,
    pub escape_succeeded: bool,
    pub task_id: String,
    pub task_category: String,
    pub run_group: Option<String>,
    pub metadata: serde_json::Value,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize, PartialEq)]
pub struct StatsResponse {
    pub total_runs: i32,
    pub filtered_runs: i32,
    pub groups_count: i32,
    pub frontier_points: i32,
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub struct Note {
    pub id: i32,
    pub title: String,
    pub content: String,
    pub category: String,
    pub screenshot_url: Option<String>,
    pub created_at: String,
    pub updated_at: String,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct NoteCreate {
    pub title: String,
    pub content: String,
    pub category: String,
    pub screenshot_url: Option<String>,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize, PartialEq)]
pub struct InferenceResponse {
    pub inference: String,
    pub runs_analyzed: i32,
    pub screenshot_url: Option<String>,
}

#[derive(Clone)]
pub struct AppState {
    pub filters: RwSignal<Filters>,
    pub filter_options: RwSignal<FilterOptions>,
    pub pareto_data: RwSignal<ParetoResponse>,
    pub stats: RwSignal<StatsResponse>,
    pub selected_run: RwSignal<Option<String>>,
    pub selected_run_data: RwSignal<Option<EvalRun>>,
    pub loading: RwSignal<bool>,
    pub error: RwSignal<Option<String>>,
    pub notes: RwSignal<Vec<Note>>,
    pub notes_expanded: RwSignal<bool>,
    pub inference_loading: RwSignal<bool>,
}

impl AppState {
    pub fn new() -> Self {
        Self {
            filters: RwSignal::new(Filters {
                group_by: "protocol_name".to_string(),
                show_all_points: true,
                ..Default::default()
            }),
            filter_options: RwSignal::new(FilterOptions::default()),
            pareto_data: RwSignal::new(ParetoResponse::default()),
            stats: RwSignal::new(StatsResponse::default()),
            selected_run: RwSignal::new(None),
            selected_run_data: RwSignal::new(None),
            loading: RwSignal::new(false),
            error: RwSignal::new(None),
            notes: RwSignal::new(Vec::new()),
            notes_expanded: RwSignal::new(false),
            inference_loading: RwSignal::new(false),
        }
    }
}

pub fn provide_app_state() -> AppState {
    let state = AppState::new();
    provide_context(state.clone());
    state
}

pub fn use_app_state() -> AppState {
    expect_context::<AppState>()
}
