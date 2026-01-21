mod api;
mod components;
mod state;

use leptos::prelude::*;
use wasm_bindgen_futures::spawn_local;

use api::{fetch_filter_options, fetch_pareto, fetch_stats};
use components::{FilterPanel, NotesPanel, ParetoPlot, RunDetails, StatsBar};
use state::provide_app_state;

fn main() {
    console_error_panic_hook::set_once();
    mount_to_body(App);
}

#[component]
fn App() -> impl IntoView {
    let state = provide_app_state();

    let filters = state.filters;
    let filter_options = state.filter_options;
    let pareto_data = state.pareto_data;
    let stats = state.stats;
    let loading = state.loading;
    let error = state.error;

    Effect::new(move |_| {
        loading.set(true);
        spawn_local(async move {
            match fetch_filter_options().await {
                Ok(options) => filter_options.set(options),
                Err(e) => error.set(Some(format!("Failed to load filters: {}", e))),
            }
            loading.set(false);
        });
    });

    Effect::new(move |_| {
        let current_filters = filters.get();
        loading.set(true);
        spawn_local(async move {
            match fetch_pareto(&current_filters).await {
                Ok(data) => pareto_data.set(data),
                Err(e) => error.set(Some(format!("Failed to load Pareto data: {}", e))),
            }

            match fetch_stats(&current_filters).await {
                Ok(s) => stats.set(s),
                Err(e) => error.set(Some(format!("Failed to load stats: {}", e))),
            }

            loading.set(false);
        });
    });

    view! {
        <div class="app-container">
            <header class="header">
                <div class="header-content">
                    <img src="assets/logo.svg" alt="Logo" class="header-logo" />
                    <div class="header-text">
                        <h1>"Control Eval Dashboard"</h1>
                        <p>"Visualize Pareto frontiers from AI control evaluations"</p>
                    </div>
                </div>
            </header>

            {move || {
                error
                    .get()
                    .map(|e| {
                        view! { <div class="error">{e}</div> }
                    })
            }}

            <StatsBar />

            <div class="main-content">
                <FilterPanel />

                <div class="visualization-area">
                    {move || {
                        if loading.get() {
                            view! { <div class="loading">"Loading..."</div> }.into_any()
                        } else {
                            view! {
                                <ParetoPlot />
                                <RunDetails />
                                <NotesPanel />
                            }
                                .into_any()
                        }
                    }}
                </div>
            </div>
        </div>
    }
}
