#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::io::Write;
use tauri::Manager;

// Native WebView downloads are not portable. Keep writes bounded, in Downloads,
// and create_new so existing user files can never be replaced.
#[tauri::command]
async fn save_document(app: tauri::AppHandle, bytes: Vec<u8>) -> Result<String, String> {
    let directory = app.path().download_dir().map_err(|_| "downloadFailed")?;
    save_document_in(&directory, &bytes).map_err(|_| "downloadFailed".into())
}

fn save_document_in(directory: &std::path::Path, bytes: &[u8]) -> std::io::Result<String> {
    if bytes.is_empty() || bytes.len() > 262144 || std::str::from_utf8(bytes).is_err() {
        return Err(std::io::Error::new(std::io::ErrorKind::InvalidInput, "invalid document"));
    }
    for index in 0..10000 {
        let name = if index == 0 { "team-email.md".into() } else { format!("team-email ({index}).md") };
        let path = directory.join(name);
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
        .invoke_handler(tauri::generate_handler![save_document])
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
        let saved = save_document_in(&home, bytes).unwrap();
        assert_eq!(std::fs::read(saved).unwrap(), bytes);
        assert_eq!(std::fs::read(home.join("team-email.md")).unwrap(), b"existing");
        assert!(save_document_in(&home, &[255]).is_err());
        assert!(save_document_in(&home, &vec![b'x'; 262145]).is_err());
        assert!(save_document_in(&home, &[]).is_err());
        std::fs::remove_dir_all(home).unwrap();
    }
}
