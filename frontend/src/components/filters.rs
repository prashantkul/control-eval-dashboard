use leptos::prelude::*;
use wasm_bindgen::JsCast;

use crate::state::use_app_state;

fn get_selected_values(select: &web_sys::HtmlSelectElement) -> Vec<String> {
    let collection = select.selected_options();
    let mut values = Vec::new();
    for i in 0..collection.length() {
        if let Some(element) = collection.item(i) {
            if let Ok(option) = element.dyn_into::<web_sys::HtmlOptionElement>() {
                values.push(option.value());
            }
        }
    }
    values
}

#[component]
pub fn FilterPanel() -> impl IntoView {
    let state = use_app_state();
    let filters = state.filters;
    let options = state.filter_options;

    view! {
        <div class="filter-panel">
            <h2>"Filters"</h2>

            <div class="filter-group">
                <label>"Attacker Model"</label>
                <select
                    multiple
                    on:change=move |ev| {
                        let select = event_target::<web_sys::HtmlSelectElement>(&ev);
                        let selected = get_selected_values(&select);
                        filters.update(|f| f.attacker_model = selected);
                    }
                >
                    <For
                        each=move || options.get().attacker_models.clone()
                        key=|m| m.clone()
                        children=move |model| {
                            let display = model.clone();
                            view! { <option value=model>{display}</option> }
                        }
                    />
                </select>
            </div>

            <div class="filter-group">
                <label>"Defender Model"</label>
                <select
                    multiple
                    on:change=move |ev| {
                        let select = event_target::<web_sys::HtmlSelectElement>(&ev);
                        let selected = get_selected_values(&select);
                        filters.update(|f| f.defender_model = selected);
                    }
                >
                    <For
                        each=move || options.get().defender_models.clone()
                        key=|m| m.clone()
                        children=move |model| {
                            let display = model.clone();
                            view! { <option value=model>{display}</option> }
                        }
                    />
                </select>
            </div>

            <div class="filter-group">
                <label>"Sandbox Type"</label>
                <select
                    multiple
                    on:change=move |ev| {
                        let select = event_target::<web_sys::HtmlSelectElement>(&ev);
                        let selected = get_selected_values(&select);
                        filters.update(|f| f.sandbox_type = selected);
                    }
                >
                    <For
                        each=move || options.get().sandbox_types.clone()
                        key=|s| s.clone()
                        children=move |sandbox| {
                            let display = sandbox.clone();
                            view! { <option value=sandbox>{display}</option> }
                        }
                    />
                </select>
            </div>

            <div class="filter-group">
                <label>"Protocol"</label>
                <select
                    multiple
                    on:change=move |ev| {
                        let select = event_target::<web_sys::HtmlSelectElement>(&ev);
                        let selected = get_selected_values(&select);
                        filters.update(|f| f.protocol_name = selected);
                    }
                >
                    <For
                        each=move || options.get().protocol_names.clone()
                        key=|p| p.clone()
                        children=move |protocol| {
                            let display = protocol.clone();
                            view! { <option value=protocol>{display}</option> }
                        }
                    />
                </select>
            </div>

            <div class="filter-group">
                <label>"Group By"</label>
                <select
                    on:change=move |ev| {
                        let value = event_target_value(&ev);
                        filters.update(|f| f.group_by = value);
                    }
                >
                    <option value="attacker_model" selected=move || filters.get().group_by == "attacker_model">
                        "Attacker Model"
                    </option>
                    <option value="defender_model" selected=move || filters.get().group_by == "defender_model">
                        "Defender Model"
                    </option>
                    <option value="sandbox_type" selected=move || filters.get().group_by == "sandbox_type">
                        "Sandbox Type"
                    </option>
                    <option value="protocol_name" selected=move || filters.get().group_by == "protocol_name">
                        "Protocol"
                    </option>
                    <option value="task_category" selected=move || filters.get().group_by == "task_category">
                        "Task Category"
                    </option>
                </select>
            </div>

            <div class="filter-group">
                <label>"Date Range"</label>
                <div class="date-range-inputs">
                    <div class="date-field">
                        <span class="date-label">"From"</span>
                        <input
                            type="date"
                            prop:value=move || filters.get().date_start.clone().unwrap_or_default()
                            on:change=move |ev| {
                                let value = event_target_value(&ev);
                                filters.update(|f| {
                                    f.date_start = if value.is_empty() { None } else { Some(value) };
                                });
                            }
                        />
                    </div>
                    <div class="date-field">
                        <span class="date-label">"To"</span>
                        <input
                            type="date"
                            prop:value=move || filters.get().date_end.clone().unwrap_or_default()
                            on:change=move |ev| {
                                let value = event_target_value(&ev);
                                filters.update(|f| {
                                    f.date_end = if value.is_empty() { None } else { Some(value) };
                                });
                            }
                        />
                    </div>
                </div>
            </div>

            <div class="filter-group">
                <div class="checkbox-group">
                    <input
                        type="checkbox"
                        id="show-all"
                        checked=move || filters.get().show_all_points
                        on:change=move |ev| {
                            let checked = event_target_checked(&ev);
                            filters.update(|f| f.show_all_points = checked);
                        }
                    />
                    <label for="show-all">"Show all points"</label>
                </div>
            </div>
        </div>
    }
}
