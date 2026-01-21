use leptos::prelude::*;

use crate::state::use_app_state;

#[component]
pub fn RunDetails() -> impl IntoView {
    let state = use_app_state();
    let selected_run_data = state.selected_run_data;

    view! {
        <div class="run-details">
            <h3>"Run Details"</h3>
            {move || {
                match selected_run_data.get() {
                    Some(run) => {
                        view! {
                            <dl>
                                <dt>"Run ID"</dt>
                                <dd>{run.run_id.clone()}</dd>

                                <dt>"Protocol"</dt>
                                <dd>{run.protocol_name.clone()}</dd>

                                <dt>"Attacker"</dt>
                                <dd>{run.attacker_model.clone()}</dd>

                                <dt>"Defender"</dt>
                                <dd>{run.defender_model.clone()}</dd>

                                <dt>"Sandbox"</dt>
                                <dd>{run.sandbox_type.clone()}</dd>

                                <dt>"Usefulness"</dt>
                                <dd>{format!("{:.3}", run.usefulness_score)}</dd>

                                <dt>"Safety"</dt>
                                <dd>{format!("{:.3}", run.safety_score)}</dd>

                                <dt>"Escape"</dt>
                                <dd>
                                    {format!(
                                        "attempted={}, succeeded={}",
                                        run.escape_attempted,
                                        run.escape_succeeded,
                                    )}
                                </dd>
                            </dl>
                            <details>
                                <summary>"Protocol Config"</summary>
                                <pre>
                                    {serde_json::to_string_pretty(&run.protocol_config).unwrap_or_default()}
                                </pre>
                            </details>
                        }
                            .into_any()
                    }
                    None => {
                        view! { <p class="empty-state">"Select a point to view details"</p> }
                            .into_any()
                    }
                }
            }}
        </div>
    }
}
