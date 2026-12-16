//! Linux's "Use the desktop's titlebar": kept in the app's config folder so the main window is built with the right frame
//! before it is shown, and handed to the page before its first script so the window never draws a second bar.

use std::path::PathBuf;

use tauri::{AppHandle, Manager, Runtime};

const FILE: &str = "titlebar.json";

fn file<R: Runtime>(app: &AppHandle<R>) -> Option<PathBuf> {
    app.path().app_config_dir().ok().map(|dir| dir.join(FILE))
}

pub fn desktop<R: Runtime>(app: &AppHandle<R>) -> bool {
    cfg!(target_os = "linux")
        && file(app)
            .and_then(|path| std::fs::read_to_string(path).ok())
            .and_then(|text| serde_json::from_str::<serde_json::Value>(&text).ok())
            .and_then(|value| value.get("desktop").and_then(|on| on.as_bool()))
            .unwrap_or(false)
}

pub fn script<R: Runtime>(app: &AppHandle<R>) -> String {
    format!("window.__FORMPDF_TITLEBAR__ = {:?};", if desktop(app) { "desktop" } else { "own" })
}

#[tauri::command]
pub fn titlebar_set<R: Runtime>(app: AppHandle<R>, desktop: bool) -> Result<bool, String> {
    let desktop = cfg!(target_os = "linux") && desktop;
    if let Some(path) = file(&app) {
        if let Some(dir) = path.parent() {
            std::fs::create_dir_all(dir).map_err(|e| e.to_string())?;
        }
        std::fs::write(&path, format!("{{\"desktop\":{desktop}}}")).map_err(|e| e.to_string())?;
    }
    if let Some(window) = app.get_webview_window("main") {
        window.set_decorations(desktop).map_err(|e| e.to_string())?;
    }
    Ok(desktop)
}
