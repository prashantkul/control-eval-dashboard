use leptos::prelude::*;
use pulldown_cmark::{Parser, html};
use wasm_bindgen::prelude::*;
use wasm_bindgen_futures::JsFuture;

use crate::api::client::{create_note, delete_note, fetch_notes, generate_inference};
use crate::state::{use_app_state, NoteCreate};

#[wasm_bindgen]
extern "C" {
    #[wasm_bindgen(js_namespace = Plotly)]
    fn toImage(element: &web_sys::Element, opts: &JsValue) -> js_sys::Promise;
}

async fn capture_plot_screenshot() -> Option<String> {
    let window = web_sys::window()?;
    let document = window.document()?;
    let plot_element = document.get_element_by_id("pareto-plot")?;

    let opts = js_sys::Object::new();
    js_sys::Reflect::set(&opts, &"format".into(), &"png".into()).ok()?;
    js_sys::Reflect::set(&opts, &"width".into(), &800.into()).ok()?;
    js_sys::Reflect::set(&opts, &"height".into(), &600.into()).ok()?;

    let promise = toImage(&plot_element, &opts.into());
    let result = JsFuture::from(promise).await.ok()?;
    let data_url = result.as_string()?;

    // Remove the "data:image/png;base64," prefix
    if let Some(base64) = data_url.strip_prefix("data:image/png;base64,") {
        Some(base64.to_string())
    } else {
        None
    }
}

fn render_markdown(content: &str) -> String {
    let parser = Parser::new(content);
    let mut html_output = String::new();
    html::push_html(&mut html_output, parser);
    html_output
}

#[component]
pub fn NotesPanel() -> impl IntoView {
    let state = use_app_state();
    let notes = state.notes;
    let notes_expanded = state.notes_expanded;
    let inference_loading = state.inference_loading;

    // Form state
    let (new_title, set_new_title) = signal(String::new());
    let (new_content, set_new_content) = signal(String::new());
    let (new_category, set_new_category) = signal("findings".to_string());
    let (show_form, set_show_form) = signal(false);

    // Load notes on mount
    Effect::new(move |_| {
        let notes = notes.clone();
        leptos::task::spawn_local(async move {
            if let Ok(fetched_notes) = fetch_notes().await {
                notes.set(fetched_notes);
            }
        });
    });

    // Create note handler
    let on_create_note = move |_| {
        let title = new_title.get();
        let content = new_content.get();
        let category = new_category.get();

        if title.is_empty() || content.is_empty() {
            return;
        }

        let note = NoteCreate {
            title,
            content,
            category,
            screenshot_url: None,
        };

        let notes = notes.clone();
        leptos::task::spawn_local(async move {
            if let Ok(created) = create_note(&note).await {
                notes.update(|n| n.insert(0, created));
            }
        });

        set_new_title.set(String::new());
        set_new_content.set(String::new());
        set_show_form.set(false);
    };

    // Delete note handler
    let on_delete = move |note_id: i32| {
        let notes = notes.clone();
        leptos::task::spawn_local(async move {
            if delete_note(note_id).await.is_ok() {
                notes.update(|n| n.retain(|note| note.id != note_id));
            }
        });
    };

    // Generate inference handler
    let on_generate_inference = move |_| {
        let notes = notes.clone();
        inference_loading.set(true);

        leptos::task::spawn_local(async move {
            // Capture screenshot first
            let screenshot = capture_plot_screenshot().await;

            match generate_inference(None, screenshot.as_deref()).await {
                Ok(response) => {
                    let note = NoteCreate {
                        title: format!("AI Analysis ({} runs)", response.runs_analyzed),
                        content: response.inference,
                        category: "inference".to_string(),
                        screenshot_url: response.screenshot_url,
                    };
                    if let Ok(created) = create_note(&note).await {
                        notes.update(|n| n.insert(0, created));
                    }
                }
                Err(e) => {
                    web_sys::console::log_1(&format!("Inference error: {}", e).into());
                }
            }
            inference_loading.set(false);
        });
    };

    view! {
        <div class="notes-panel">
            <div class="notes-header" on:click=move |_| notes_expanded.update(|e| *e = !*e)>
                <h3>
                    {move || if notes_expanded.get() { "▼" } else { "▶" }}
                    " Notes & Observations"
                    <span class="note-count">"(" {move || notes.get().len()} ")"</span>
                </h3>
            </div>

            <Show when=move || notes_expanded.get()>
                <div class="notes-content">
                    <div class="notes-actions">
                        <button
                            class="btn btn-primary"
                            on:click=move |_| set_show_form.update(|s| *s = !*s)
                        >
                            {move || if show_form.get() { "Cancel" } else { "+ Add Note" }}
                        </button>
                        <button
                            class="btn btn-secondary"
                            on:click=on_generate_inference
                            disabled=move || inference_loading.get()
                        >
                            {move || if inference_loading.get() { "Generating..." } else { "Generate AI Analysis" }}
                        </button>
                    </div>

                    <Show when=move || show_form.get()>
                        <div class="note-form">
                            <input
                                type="text"
                                placeholder="Title"
                                class="note-input"
                                prop:value=move || new_title.get()
                                on:input=move |ev| set_new_title.set(event_target_value(&ev))
                            />
                            <select
                                class="note-select"
                                on:change=move |ev| set_new_category.set(event_target_value(&ev))
                            >
                                <option value="findings" selected=true>"Findings"</option>
                                <option value="inference">"AI Inference"</option>
                                <option value="todo">"TODO"</option>
                                <option value="general">"General"</option>
                            </select>
                            <textarea
                                placeholder="Content (supports markdown)"
                                class="note-textarea"
                                prop:value=move || new_content.get()
                                on:input=move |ev| set_new_content.set(event_target_value(&ev))
                            />
                            <button class="btn btn-primary" on:click=on_create_note>
                                "Save Note"
                            </button>
                        </div>
                    </Show>

                    <div class="notes-list">
                        <For
                            each=move || notes.get()
                            key=|note| note.id
                            children=move |note| {
                                let note_id = note.id;
                                let is_inference = note.category == "inference";
                                let content_html = render_markdown(&note.content);
                                let title = note.title.clone();
                                let category = note.category.clone();
                                let date = note.created_at[..10].to_string();

                                if is_inference {
                                    let category_class = format!("note-category category-{}", category);
                                    let screenshot = note.screenshot_url.clone();
                                    view! {
                                        <details class="note-card note-inference">
                                            <summary class="note-header-collapsible">
                                                <span class=category_class>
                                                    {category}
                                                </span>
                                                <h4 class="note-title-inline">{title}</h4>
                                                <span class="note-date">{date}</span>
                                                <span class="expand-icon"></span>
                                            </summary>
                                            {screenshot.map(|url| view! {
                                                <details class="screenshot-container">
                                                    <summary class="screenshot-thumbnail-wrapper">
                                                        <img src=url.clone() alt="Pareto plot" class="screenshot-thumbnail" />
                                                        <span class="screenshot-expand-hint">"Click to expand"</span>
                                                    </summary>
                                                    <div class="screenshot-fullsize">
                                                        <img src=url alt="Pareto plot" class="screenshot-full" />
                                                    </div>
                                                </details>
                                            })}
                                            <div class="note-body markdown-content" inner_html=content_html></div>
                                        </details>
                                    }.into_any()
                                } else {
                                    let category_class = format!("note-category category-{}", category);
                                    view! {
                                        <div class="note-card">
                                            <div class="note-header">
                                                <span class=category_class>
                                                    {category}
                                                </span>
                                                <span class="note-date">{date}</span>
                                                <button
                                                    class="btn-delete"
                                                    on:click=move |_| on_delete(note_id)
                                                >
                                                    "x"
                                                </button>
                                            </div>
                                            <h4 class="note-title">{title}</h4>
                                            <div class="note-body markdown-content" inner_html=content_html></div>
                                        </div>
                                    }.into_any()
                                }
                            }
                        />
                    </div>
                </div>
            </Show>
        </div>
    }
}
