// SPDX-License-Identifier: Apache-2.0
use std::{env, fs, path::PathBuf, process::Command};

fn main() {
    if env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("windows")
        || env::var("CARGO_CFG_TARGET_ENV").as_deref() != Ok("msvc")
    {
        return;
    }
    let icon = "../../src/stickloom/studio_assets/stickloom-brand.ico";
    println!("cargo:rerun-if-changed={icon}");
    let icon = fs::canonicalize(icon).expect("Locate the StickLoom Windows icon");
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output folder"));
    let script = out.join("stickloom-icon.rc");
    let resource = out.join("stickloom-icon.res");
    let icon_path = icon.to_string_lossy().trim_start_matches(r"\\?\").replace('\\', "/");
    fs::write(&script, format!("101 ICON \"{icon_path}\"\n"))
        .expect("Write the Windows icon resource script");
    let status = Command::new("rc.exe")
        .arg("/nologo")
        .arg("/fo")
        .arg(&resource)
        .arg(&script)
        .status()
        .expect("Run the Windows SDK resource compiler");
    assert!(status.success(), "Compile the StickLoom icon resource");
    println!("cargo:rustc-link-arg-bin=stickloom-studio={}", resource.display());
}
