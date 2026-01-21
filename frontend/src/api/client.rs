use gloo_net::http::Request;

use crate::state::{EvalRun, FilterOptions, Filters, InferenceResponse, Note, NoteCreate, ParetoResponse, StatsResponse};

const API_BASE: &str = "https://eval-monitor-backend-779220845238.us-west1.run.app/api";

pub async fn fetch_filter_options() -> Result<FilterOptions, String> {
    Request::get(&format!("{}/filters", API_BASE))
        .send()
        .await
        .map_err(|e| e.to_string())?
        .json()
        .await
        .map_err(|e| e.to_string())
}

pub async fn fetch_pareto(filters: &Filters) -> Result<ParetoResponse, String> {
    let mut url = format!("{}/pareto?group_by={}", API_BASE, filters.group_by);

    for model in &filters.attacker_model {
        url.push_str(&format!("&attacker_model={}", model));
    }
    for model in &filters.defender_model {
        url.push_str(&format!("&defender_model={}", model));
    }
    for sandbox in &filters.sandbox_type {
        url.push_str(&format!("&sandbox_type={}", sandbox));
    }
    for protocol in &filters.protocol_name {
        url.push_str(&format!("&protocol_name={}", protocol));
    }
    for category in &filters.task_category {
        url.push_str(&format!("&task_category={}", category));
    }
    for group in &filters.run_group {
        url.push_str(&format!("&run_group={}", group));
    }
    if let Some(ref date) = filters.date_start {
        url.push_str(&format!("&date_start={}", date));
    }
    if let Some(ref date) = filters.date_end {
        url.push_str(&format!("&date_end={}", date));
    }

    Request::get(&url)
        .send()
        .await
        .map_err(|e| e.to_string())?
        .json()
        .await
        .map_err(|e| e.to_string())
}

pub async fn fetch_stats(filters: &Filters) -> Result<StatsResponse, String> {
    let mut url = format!("{}/stats?", API_BASE);

    for model in &filters.attacker_model {
        url.push_str(&format!("&attacker_model={}", model));
    }
    for model in &filters.defender_model {
        url.push_str(&format!("&defender_model={}", model));
    }
    for sandbox in &filters.sandbox_type {
        url.push_str(&format!("&sandbox_type={}", sandbox));
    }
    for protocol in &filters.protocol_name {
        url.push_str(&format!("&protocol_name={}", protocol));
    }
    for category in &filters.task_category {
        url.push_str(&format!("&task_category={}", category));
    }
    for group in &filters.run_group {
        url.push_str(&format!("&run_group={}", group));
    }
    if let Some(ref date) = filters.date_start {
        url.push_str(&format!("&date_start={}", date));
    }
    if let Some(ref date) = filters.date_end {
        url.push_str(&format!("&date_end={}", date));
    }

    Request::get(&url)
        .send()
        .await
        .map_err(|e| e.to_string())?
        .json()
        .await
        .map_err(|e| e.to_string())
}

pub async fn fetch_run_details(run_id: &str) -> Result<EvalRun, String> {
    Request::get(&format!("{}/runs/{}", API_BASE, run_id))
        .send()
        .await
        .map_err(|e| e.to_string())?
        .json()
        .await
        .map_err(|e| e.to_string())
}

pub async fn fetch_notes() -> Result<Vec<Note>, String> {
    Request::get(&format!("{}/notes", API_BASE))
        .send()
        .await
        .map_err(|e| e.to_string())?
        .json()
        .await
        .map_err(|e| e.to_string())
}

pub async fn create_note(note: &NoteCreate) -> Result<Note, String> {
    Request::post(&format!("{}/notes", API_BASE))
        .header("Content-Type", "application/json")
        .body(serde_json::to_string(note).map_err(|e| e.to_string())?)
        .map_err(|e| e.to_string())?
        .send()
        .await
        .map_err(|e| e.to_string())?
        .json()
        .await
        .map_err(|e| e.to_string())
}

pub async fn delete_note(note_id: i32) -> Result<(), String> {
    let response = Request::delete(&format!("{}/notes/{}", API_BASE, note_id))
        .send()
        .await
        .map_err(|e| e.to_string())?;

    if response.ok() {
        Ok(())
    } else {
        Err(format!("Failed to delete note: {}", response.status()))
    }
}

pub async fn generate_inference(context: Option<&str>, screenshot: Option<&str>) -> Result<InferenceResponse, String> {
    let body = match (context, screenshot) {
        (Some(ctx), Some(img)) => format!(
            r#"{{"context": "{}", "screenshot": "{}"}}"#,
            ctx.replace('"', "\\\""),
            img
        ),
        (Some(ctx), None) => format!(r#"{{"context": "{}"}}"#, ctx.replace('"', "\\\"")),
        (None, Some(img)) => format!(r#"{{"context": null, "screenshot": "{}"}}"#, img),
        (None, None) => r#"{"context": null}"#.to_string(),
    };

    Request::post(&format!("{}/inference", API_BASE))
        .header("Content-Type", "application/json")
        .body(body)
        .map_err(|e| e.to_string())?
        .send()
        .await
        .map_err(|e| e.to_string())?
        .json()
        .await
        .map_err(|e| e.to_string())
}
