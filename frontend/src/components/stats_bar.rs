use leptos::prelude::*;

use crate::state::use_app_state;

#[component]
pub fn StatsBar() -> impl IntoView {
    let state = use_app_state();
    let stats = state.stats;

    view! {
        <div class="stats-bar">
            <div class="stat-card">
                <div class="stat-value">{move || stats.get().total_runs}</div>
                <div class="stat-label">"Total Runs"</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{move || stats.get().filtered_runs}</div>
                <div class="stat-label">"Filtered Runs"</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{move || stats.get().groups_count}</div>
                <div class="stat-label">"Groups"</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{move || stats.get().frontier_points}</div>
                <div class="stat-label">"Frontier Points"</div>
            </div>
        </div>
    }
}
