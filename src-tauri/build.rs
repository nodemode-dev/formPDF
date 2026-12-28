fn main() {
    tauri_build::try_build(tauri_build::Attributes::new().app_manifest(
        tauri_build::AppManifest::new().commands(&["print_window", "set_window_title", "app_ready", "text_edit", "desktop_entry_status", "desktop_entry_set", "ui_scale_get", "ui_scale_set", "titlebar_set", "window_store_set", "close_heard"]),
    ))
    .expect("the tauri build step failed");
}
