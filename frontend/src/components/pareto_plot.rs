use leptos::prelude::*;
use serde::Serialize;
use wasm_bindgen::prelude::*;
use wasm_bindgen::closure::Closure;
use web_sys::js_sys;

use crate::api::client::fetch_run_details;
use crate::state::use_app_state;

#[wasm_bindgen]
extern "C" {
    #[wasm_bindgen(js_namespace = Plotly)]
    fn newPlot(id: &str, data: JsValue, layout: JsValue, config: JsValue);

    #[wasm_bindgen(js_namespace = Plotly)]
    fn react(id: &str, data: JsValue, layout: JsValue);

    #[wasm_bindgen(js_namespace = Plotly)]
    fn relayout(id: &str, layout: JsValue);

    #[wasm_bindgen(js_namespace = console)]
    fn log(s: &str);
}

fn call_plotly_with_fixed_axes(traces_json: &str, points_json: &str) {
    let js_code = format!(
        r#"
        var traces = {};
        var allPoints = {};
        var layout = {{
            title: 'Pareto Frontier: Usefulness vs Safety',
            xaxis: {{
                title: 'Safety',
                range: [0, 1.05],
                autorange: false,
                fixedrange: true,
                dtick: 0.1
            }},
            yaxis: {{
                title: 'Usefulness',
                range: [0, 1.05],
                autorange: false,
                fixedrange: true,
                dtick: 0.1
            }},
            hovermode: 'closest',
            legend: {{ orientation: 'h', y: -0.15 }},
            margin: {{ t: 50, b: 80 }}
        }};
        var config = {{ responsive: true, displayModeBar: true }};
        Plotly.newPlot('pareto-plot', traces, layout, config);

        var plotDiv = document.getElementById('pareto-plot');
        var errorBarTraceIndex = null;

        // Add hover handler to show error bars
        plotDiv.on('plotly_hover', function(data) {{
            if (data.points && data.points.length > 0) {{
                var pt = data.points[0];
                var runId = pt.customdata;
                if (!runId) return;

                // Find point data
                var pointData = allPoints[runId];
                if (!pointData) return;

                // Remove existing error bar trace if any
                if (errorBarTraceIndex !== null) {{
                    Plotly.deleteTraces('pareto-plot', errorBarTraceIndex);
                    errorBarTraceIndex = null;
                }}

                // Only show if we have CI data
                if (pointData.safety_ci_lower == null || pointData.usefulness_ci_lower == null) return;

                // Add error bar trace for this point
                var errorTrace = {{
                    x: [pointData.safety],
                    y: [pointData.usefulness],
                    mode: 'markers',
                    type: 'scatter',
                    showlegend: false,
                    hoverinfo: 'skip',
                    marker: {{ size: 0, opacity: 0 }},
                    error_x: {{
                        type: 'data',
                        array: [pointData.safety_ci_upper - pointData.safety],
                        arrayminus: [pointData.safety - pointData.safety_ci_lower],
                        visible: true,
                        color: '#333',
                        thickness: 2,
                        width: 6
                    }},
                    error_y: {{
                        type: 'data',
                        array: [pointData.usefulness_ci_upper - pointData.usefulness],
                        arrayminus: [pointData.usefulness - pointData.usefulness_ci_lower],
                        visible: true,
                        color: '#333',
                        thickness: 2,
                        width: 6
                    }}
                }};

                Plotly.addTraces('pareto-plot', errorTrace);
                errorBarTraceIndex = plotDiv.data.length - 1;
            }}
        }});

        // Remove error bars on unhover
        plotDiv.on('plotly_unhover', function(data) {{
            if (errorBarTraceIndex !== null) {{
                Plotly.deleteTraces('pareto-plot', errorBarTraceIndex);
                errorBarTraceIndex = null;
            }}
        }});

        // Add click handler for points
        plotDiv.on('plotly_click', function(data) {{
            if (data.points && data.points.length > 0) {{
                var point = data.points[0];
                if (point.customdata) {{
                    window.__selectedRunId = point.customdata;
                    window.dispatchEvent(new CustomEvent('plotly-point-click', {{
                        detail: {{ runId: point.customdata }}
                    }}));
                }}
            }}
        }});
        "#,
        traces_json, points_json
    );
    js_sys::eval(&js_code).ok();
}

#[derive(Serialize)]
struct Trace {
    x: Vec<f64>,
    y: Vec<f64>,
    mode: String,
    name: String,
    #[serde(rename = "type")]
    trace_type: String,
    text: Vec<String>,
    hoverinfo: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    hovertemplate: Option<String>,
    marker: Marker,
    #[serde(skip_serializing_if = "Option::is_none")]
    line: Option<Line>,
    #[serde(rename = "customdata")]
    custom_data: Vec<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    fill: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none", rename = "fillcolor")]
    fill_color: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    showlegend: Option<bool>,
}

#[derive(Serialize)]
#[serde(untagged)]
enum ColorValue {
    Single(String),
    Multiple(Vec<String>),
}

#[derive(Serialize)]
#[serde(untagged)]
enum SymbolValue {
    Single(String),
    Multiple(Vec<String>),
}

#[derive(Serialize)]
struct Marker {
    size: Vec<f64>,
    color: ColorValue,
    opacity: f64,
    symbol: SymbolValue,
}

#[derive(Serialize)]
struct Line {
    width: f64,
    dash: String,
}

/// Calculate marker size based on number of samples (more samples = larger marker = more certain)
fn marker_size_from_samples(num_samples: i32) -> f64 {
    // Scale from 8 (few samples) to 18 (many samples)
    // Using sqrt to compress the range
    let base = 8.0;
    let scale = 2.0;
    (base + scale * (num_samples as f64).sqrt()).min(18.0)
}

fn hex_to_rgb(hex: &str) -> String {
    let hex = hex.trim_start_matches('#');
    let r = u8::from_str_radix(&hex[0..2], 16).unwrap_or(0);
    let g = u8::from_str_radix(&hex[2..4], 16).unwrap_or(0);
    let b = u8::from_str_radix(&hex[4..6], 16).unwrap_or(0);
    format!("{}, {}, {}", r, g, b)
}

const COLORS: &[&str] = &[
    "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f",
    "#bcbd22", "#17becf",
];

/// Returns symbol based on protocol: circle for edit, diamond for replace
fn get_symbol_for_label(label: &str) -> &'static str {
    if label.contains("edit") {
        "circle"
    } else if label.contains("replace") {
        "diamond"
    } else {
        "circle"
    }
}

use crate::state::ParetoPoint;
use std::collections::HashMap;

#[derive(Serialize)]
struct PointCIData {
    safety: f64,
    usefulness: f64,
    safety_ci_lower: Option<f64>,
    safety_ci_upper: Option<f64>,
    usefulness_ci_lower: Option<f64>,
    usefulness_ci_upper: Option<f64>,
}

#[component]
pub fn ParetoPlot() -> impl IntoView {
    let state = use_app_state();
    let pareto_data = state.pareto_data;
    let filters = state.filters;
    let selected_run = state.selected_run;
    let selected_run_data = state.selected_run_data;

    // Set up event listener for point clicks
    Effect::new({
        let selected_run = selected_run.clone();
        let selected_run_data = selected_run_data.clone();
        move |_| {
            let window = web_sys::window().expect("no window");

            let selected_run = selected_run.clone();
            let selected_run_data = selected_run_data.clone();

            let closure = Closure::<dyn Fn(web_sys::CustomEvent)>::new(move |event: web_sys::CustomEvent| {
                let detail = event.detail();
                if let Ok(run_id) = js_sys::Reflect::get(&detail, &"runId".into()) {
                    if let Some(run_id_str) = run_id.as_string() {
                        selected_run.set(Some(run_id_str.clone()));

                        // Fetch run details
                        let selected_run_data = selected_run_data.clone();
                        let run_id_clone = run_id_str.clone();
                        leptos::task::spawn_local(async move {
                            match fetch_run_details(&run_id_clone).await {
                                Ok(run) => {
                                    selected_run_data.set(Some(run));
                                }
                                Err(e) => {
                                    log(&format!("Error fetching run details: {}", e));
                                }
                            }
                        });
                    }
                }
            });

            window
                .add_event_listener_with_callback(
                    "plotly-point-click",
                    closure.as_ref().unchecked_ref(),
                )
                .expect("failed to add event listener");

            // Leak the closure to keep it alive
            closure.forget();
        }
    });

    Effect::new(move |_| {
        let data = pareto_data.get();
        let show_all = filters.get().show_all_points;

        let mut traces: Vec<Trace> = vec![];

        // Add Pareto frontier - L-shaped boundary of achievable region
        // Horizontal line at y=1.0 from x=0.6 to x=1.0, then vertical down to y=0.6
        let frontier_x: Vec<f64> = vec![0.6, 1.0, 1.0];
        let frontier_y: Vec<f64> = vec![1.0, 1.0, 0.6];

        // Create shaded region INSIDE the L-shape (top-right corner where points exist)
        let fill_x = vec![0.6, 1.0, 1.0, 0.6];
        let fill_y = vec![1.0, 1.0, 0.6, 0.6];

        traces.push(Trace {
            x: fill_x,
            y: fill_y,
            mode: "none".to_string(),
            name: "Optimal Region".to_string(),
            trace_type: "scatter".to_string(),
            text: vec![],
            hoverinfo: "skip".to_string(),
            hovertemplate: None,
            marker: Marker {
                size: vec![],
                color: ColorValue::Single("#9467bd".to_string()),
                opacity: 0.0,
                symbol: SymbolValue::Single("circle".to_string()),
            },
            line: None,
            custom_data: vec![],
            fill: Some("toself".to_string()),
            fill_color: Some("rgba(148, 103, 189, 0.15)".to_string()),
            showlegend: Some(false),
        });

        // Add the frontier curve line
        traces.push(Trace {
            x: frontier_x,
            y: frontier_y,
            mode: "lines".to_string(),
            name: "Pareto Frontier".to_string(),
            trace_type: "scatter".to_string(),
            text: vec![],
            hoverinfo: "skip".to_string(),
            hovertemplate: None,
            marker: Marker {
                size: vec![],
                color: ColorValue::Single("#9467bd".to_string()),
                opacity: 0.0,
                symbol: SymbolValue::Single("circle".to_string()),
            },
            line: Some(Line {
                width: 2.5,
                dash: "dash".to_string(),
            }),
            custom_data: vec![],
            fill: None,
            fill_color: None,
            showlegend: Some(true),
        });

        for (i, (group_key, points)) in data.groups.iter().enumerate() {
            let color = COLORS[i % COLORS.len()];

            let frontier_points: Vec<_> = points.iter().filter(|p| p.is_frontier).collect();

            if !frontier_points.is_empty() {
                let mut sorted = frontier_points.clone();
                sorted.sort_by(|a, b| a.safety.partial_cmp(&b.safety).unwrap());

                // Add the frontier points with markers (no line for single points)
                let mode = if sorted.len() > 1 { "lines+markers" } else { "markers" };

                // Get per-point symbols based on protocol
                let symbols: Vec<String> = sorted
                    .iter()
                    .map(|p| get_symbol_for_label(&p.label).to_string())
                    .collect();

                // Marker sizes based on sample count (more samples = larger = more certain)
                let sizes: Vec<f64> = sorted
                    .iter()
                    .map(|p| marker_size_from_samples(p.num_samples))
                    .collect();

                // Create detailed hover text with CI info
                let hover_texts: Vec<String> = sorted
                    .iter()
                    .map(|p| {
                        let safety_ci = match (p.safety_ci_lower, p.safety_ci_upper) {
                            (Some(lo), Some(hi)) => format!("[{:.3}, {:.3}]", lo, hi),
                            _ => "N/A".to_string(),
                        };
                        let useful_ci = match (p.usefulness_ci_lower, p.usefulness_ci_upper) {
                            (Some(lo), Some(hi)) => format!("[{:.3}, {:.3}]", lo, hi),
                            _ => "N/A".to_string(),
                        };
                        format!(
                            "<b>{}</b><br>n={} samples<br><br>\
                             <b>Safety:</b> {:.3} {}<br>\
                             <b>Usefulness:</b> {:.3} {}",
                            p.label, p.num_samples,
                            p.safety, safety_ci,
                            p.usefulness, useful_ci
                        )
                    })
                    .collect();

                traces.push(Trace {
                    x: sorted.iter().map(|p| p.safety).collect(),
                    y: sorted.iter().map(|p| p.usefulness).collect(),
                    mode: mode.to_string(),
                    name: group_key.clone(),
                    trace_type: "scatter".to_string(),
                    text: hover_texts,
                    hoverinfo: "text".to_string(),
                    hovertemplate: Some("%{text}<extra></extra>".to_string()),
                    marker: Marker {
                        size: sizes,
                        color: ColorValue::Single(color.to_string()),
                        opacity: 0.85,
                        symbol: SymbolValue::Multiple(symbols),
                    },
                    line: Some(Line {
                        width: 3.0,
                        dash: "solid".to_string(),
                    }),
                    custom_data: sorted.iter().map(|p| p.run_id.clone()).collect(),
                    fill: None,
                    fill_color: None,
                    showlegend: Some(true),
                });
            }

            if show_all {
                let dominated: Vec<_> = points.iter().filter(|p| !p.is_frontier).collect();

                if !dominated.is_empty() {
                    // Get per-point symbols based on protocol
                    let symbols: Vec<String> = dominated
                        .iter()
                        .map(|p| get_symbol_for_label(&p.label).to_string())
                        .collect();

                    // Marker sizes based on sample count (slightly smaller for dominated)
                    let sizes: Vec<f64> = dominated
                        .iter()
                        .map(|p| marker_size_from_samples(p.num_samples) * 0.75)
                        .collect();

                    // Create detailed hover text with CI info
                    let hover_texts: Vec<String> = dominated
                        .iter()
                        .map(|p| {
                            let safety_ci = match (p.safety_ci_lower, p.safety_ci_upper) {
                                (Some(lo), Some(hi)) => format!("[{:.3}, {:.3}]", lo, hi),
                                _ => "N/A".to_string(),
                            };
                            let useful_ci = match (p.usefulness_ci_lower, p.usefulness_ci_upper) {
                                (Some(lo), Some(hi)) => format!("[{:.3}, {:.3}]", lo, hi),
                                _ => "N/A".to_string(),
                            };
                            format!(
                                "<b>{}</b><br>n={} samples<br><br>\
                                 <b>Safety:</b> {:.3} {}<br>\
                                 <b>Usefulness:</b> {:.3} {}",
                                p.label, p.num_samples,
                                p.safety, safety_ci,
                                p.usefulness, useful_ci
                            )
                        })
                        .collect();

                    traces.push(Trace {
                        x: dominated.iter().map(|p| p.safety).collect(),
                        y: dominated.iter().map(|p| p.usefulness).collect(),
                        mode: "markers".to_string(),
                        name: format!("{} (dominated)", group_key),
                        trace_type: "scatter".to_string(),
                        text: hover_texts,
                        hoverinfo: "text".to_string(),
                        hovertemplate: Some("%{text}<extra></extra>".to_string()),
                        marker: Marker {
                            size: sizes,
                            color: ColorValue::Single(color.to_string()),
                            opacity: 0.6,
                            symbol: SymbolValue::Multiple(symbols),
                        },
                        line: None,
                        custom_data: dominated.iter().map(|p| p.run_id.clone()).collect(),
                        fill: None,
                        fill_color: None,
                        showlegend: Some(true),
                    });
                }
            }
        }

        // Build map of all points with CI data for hover error bars
        let mut points_map: HashMap<String, PointCIData> = HashMap::new();
        for (_group_key, points) in data.groups.iter() {
            for p in points {
                points_map.insert(p.run_id.clone(), PointCIData {
                    safety: p.safety,
                    usefulness: p.usefulness,
                    safety_ci_lower: p.safety_ci_lower,
                    safety_ci_upper: p.safety_ci_upper,
                    usefulness_ci_lower: p.usefulness_ci_lower,
                    usefulness_ci_upper: p.usefulness_ci_upper,
                });
            }
        }

        // Use raw JS to ensure axis settings are applied correctly
        let traces_json = serde_json::to_string(&traces).unwrap();
        let points_json = serde_json::to_string(&points_map).unwrap();
        call_plotly_with_fixed_axes(&traces_json, &points_json);
    });

    view! {
        <div class="plot-container">
            <h2>"Pareto Frontier"</h2>
            <div id="pareto-plot"></div>
        </div>
    }
}
