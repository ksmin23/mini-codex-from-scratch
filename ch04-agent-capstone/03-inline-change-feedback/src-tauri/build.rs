use std::{env, path::Path, process::Command};

fn main() {
    println!("cargo:rerun-if-env-changed=MINI_CODEX_SANTA_BUILD_CHECK");
    if cfg!(target_os = "macos") && env::var_os("MINI_CODEX_SANTA_BUILD_CHECK").is_some() {
        let checker = Path::new(env!("CARGO_MANIFEST_DIR")).join("../scripts/desktop-check.mjs");
        println!("cargo:rerun-if-changed={}", checker.display());
        let helper = env::current_exe().expect("resolve running Cargo helper");
        let status = Command::new("node")
            .arg(checker)
            .arg("--helper")
            .arg(&helper)
            .status()
            .expect("start read-only Santa check");
        assert!(
            status.success(),
            "Santa check failed for {}",
            helper.display()
        );
    }
    tauri_build::build();
}
