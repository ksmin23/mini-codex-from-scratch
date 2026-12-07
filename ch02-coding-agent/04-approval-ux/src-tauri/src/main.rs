#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::io::Write;
use tauri::Manager;
use tauri_plugin_dialog::DialogExt;

#[tauri::command]
async fn choose_code_folder(app: tauri::AppHandle) -> Result<Option<String>, String> {
    tauri::async_runtime::spawn_blocking(move || {
        app.dialog().file().blocking_pick_folder().map(|path| path.into_path().map(|p|p.to_string_lossy().into_owned()).map_err(|_|"folderUnavailable".to_string())).transpose()
    }).await.map_err(|_|"folderUnavailable".to_string())?
}


// Native WebView downloads are not portable. Keep writes bounded, in Downloads,
// and create_new so existing user files can never be replaced.
#[tauri::command]
async fn save_document(app: tauri::AppHandle, bytes: Vec<u8>, name: Option<String>) -> Result<String, String> {
    let directory = app.path().download_dir().map_err(|_| "downloadFailed")?;
    save_document_in(&directory, &bytes, name.as_deref().unwrap_or("team-email.md")).map_err(|_| "downloadFailed".into())
}

fn save_document_in(directory: &std::path::Path, bytes: &[u8], name: &str) -> std::io::Result<String> {
    if !matches!(name, "team-email.md" | "monthly-summary.csv" | "coding-result.md") || bytes.is_empty() || bytes.len() > 262144 || std::str::from_utf8(bytes).is_err() {
        return Err(std::io::Error::new(std::io::ErrorKind::InvalidInput, "invalid document"));
    }
    for index in 0..10000 {
        let parts: Vec<_> = name.split('.').collect();
        let filename = if index == 0 { name.to_string() } else { format!("{} ({index}).{}", parts[0], parts[1]) };
        let path = directory.join(filename);
        match std::fs::OpenOptions::new().write(true).create_new(true).open(&path) {
            Ok(mut file) => {
                if let Err(error) = file.write_all(bytes).and_then(|_| file.sync_all()) {
                    drop(file);
                    let _ = std::fs::remove_file(&path);
                    return Err(error);
                }
                return Ok(path.display().to_string());
            }
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => continue,
            Err(error) => return Err(error),
        }
    }
    Err(std::io::Error::new(std::io::ErrorKind::AlreadyExists, "no available filename"))
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![save_document, choose_code_folder])
        .run(tauri::generate_context!())
        .expect("could not start Mini-Codex");
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn preserves_existing_files_and_original_utf8_bytes() {
        let home = std::env::temp_dir().join(format!("mini-document-test-{}", std::process::id()));
        std::fs::create_dir(&home).unwrap();
        std::fs::write(home.join("team-email.md"), b"existing").unwrap();
        let bytes = "# 이메일\n\n원본 바이트\n".as_bytes();
        let saved = save_document_in(&home, bytes, "team-email.md").unwrap();
        assert_eq!(std::fs::read(saved).unwrap(), bytes);
        assert_eq!(std::fs::read(home.join("team-email.md")).unwrap(), b"existing");
        assert!(save_document_in(&home, &[255], "team-email.md").is_err());
        assert!(save_document_in(&home, &vec![b'x'; 262145], "team-email.md").is_err());
        assert!(save_document_in(&home, &[], "team-email.md").is_err());
        assert!(save_document_in(&home, bytes, "../other.md").is_err());
        let csv=b"month,total_amount\n2026-01,1.00\n";
        let saved=save_document_in(&home, csv, "monthly-summary.csv").unwrap();
        assert_eq!(std::fs::read(saved).unwrap(),csv);
        let coding = save_document_in(&home, b"# Hosted coding result\n", "coding-result.md").unwrap();
        assert_eq!(std::fs::read(coding).unwrap(), b"# Hosted coding result\n");
        std::fs::remove_dir_all(home).unwrap();
    }
}
