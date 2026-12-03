// SPDX-License-Identifier: Apache-2.0
use std::{env, path::PathBuf, process::Command};

fn main() {
    if env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("windows")
        || env::var("CARGO_CFG_TARGET_ENV").as_deref() != Ok("msvc")
    {
        return;
    }

    let manifest = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Cargo manifest path"));
    let source = manifest.join("../windows-version.rc");
    let object = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output path"))
        .join("stickloom-version.res");
    println!("cargo:rerun-if-changed={}", source.display());
    let status = Command::new("rc.exe")
        .arg("/nologo")
        .arg("/fo")
        .arg(&object)
        .arg(&source)
        .status()
        .expect("Run Cargo from the Visual Studio Developer PowerShell with the Windows SDK");
    assert!(status.success(), "Windows version resource compilation failed");
    println!(
        "cargo:rustc-link-arg-bin={}={}",
        env::var("CARGO_PKG_NAME").expect("Cargo package name"),
        object.display()
    );
}
